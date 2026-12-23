"""Tests of the questions to the open model, with a server that is not a model."""

import argparse
import contextlib
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from webster_1913 import ask

TEXT = "AS. h&?;tu; akin to Gr. &?; a fire + &?;&?;&?; one, Icel. brðr."
ITEMS = {
    "1": ("hole", "h&?;tu", "-", "-"),
    "2": ("hole", "&?;", "-", "-"),
    "3": ("hole", "&?;&?;&?;", "-", "-"),
    "4": ("vowel", "brðr", "-", "-"),
}


class Server(BaseHTTPRequestHandler):
    asked: list[dict] = []
    replies: list[str] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.asked.append(body)
        content = self.replies.pop(0)
        head = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
        delta = {"index": 0, "delta": {"content": content}, "finish_reason": "stop"}
        usage = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for part in {"choices": [delta]}, {"choices": [], "usage": usage}:
            self.wfile.write(f"data: {json.dumps(head | part)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_):
        pass


class Questions(unittest.TestCase):
    def test_prompt_numbers_the_places(self):
        lines = ask.prompt("heat", TEXT, ITEMS).split("\n")
        self.assertEqual(
            lines[1],
            "Etymology: AS. ⟦1: h_tu⟧; akin to Gr. ⟦2⟧ a fire + ⟦3⟧ one, Icel. ⟦4: brðr⟧.",
        )
        self.assertEqual(
            lines[3:5], ["2: a missing word (Gr.)", "3: a missing word of 3 letters (Gr.)"]
        )

    def test_form_of_the_answers(self):
        good = {"1": "hǣtu", "2": "πῦρ", "3": "ἕνα", "4": "brōðir"}
        bad = {"1": "hot", "2": "pyr", "3": "εἷς τις", "4": "bruder"}
        for n, item in ITEMS.items():
            greek = n in "23"
            self.assertTrue(ask.fits(item, good[n], greek), good[n])
            self.assertFalse(ask.fits(item, bad[n], greek), bad[n])

    def test_answer_among_other_text(self):
        content = '<think>{"1": "x"}</think>Here: ```json\n{"1": " h\u0113tu ", "2": 3}\n```'
        self.assertEqual(ask.read_answer(content), {"1": "hētu"})
        self.assertEqual(ask.read_answer("no idea"), {})


class Run(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/v1"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        Server.asked.clear()

    def work(self, places, *options: str) -> str:
        parser = argparse.ArgumentParser()
        ask.add_arguments(parser)
        with (
            mock.patch.object(ask, "ANSWERS", self.folder),
            mock.patch.object(ask, "open_places", return_value=places),
            # the usage file of the user must not be touched
            mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.folder)}),
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            ask.work(parser.parse_args(["run", *options]))
        return out.getvalue()

    def usage(self) -> list[dict]:
        path = self.folder / "llm7shi" / "usage.jsonl"
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def test_answers_are_kept_and_not_asked_again(self):
        Server.replies[:] = [
            "nonsense",  # asked a second time
            '{"1": "hǣtu", "2": "πῦρ", "3": "?", "4": "brūðr"}',
            '{"1": "pyr"}',
        ]
        places = [("heat#1", TEXT, ITEMS), ("fire#1", "Gr. &?;.", {"1": ITEMS["2"]})]
        model = f"openai:a/b@{self.url}"
        self.work(places, "-m", model)
        out = self.work(places, "-m", model)
        done = ask.read_done(self.folder / "openai_a_b" / "run.jsonl")
        self.assertEqual(len(Server.asked), 3)
        self.assertNotIn("temperature", Server.asked[0])
        self.assertEqual(Server.asked[0]["max_tokens"], 8192)
        self.assertEqual([m["role"] for m in Server.asked[2]["messages"]], ["system", "user"])
        self.assertEqual(done["heat#1"]["model"], "openai:a/b")
        self.assertEqual(done["heat#1"]["answers"]["2"], "πῦρ")
        self.assertEqual((done["heat#1"]["unfit"], done["fire#1"]["unfit"]), ([], ["1"]))
        self.assertIn("hole\tunknown\t1", out)
        # one record for the run, with the rejected answer; none for the run that asked nothing
        self.assertEqual([(u["model"], u["total_tokens"]) for u in self.usage()], [(model, 36)])

    def test_empty_answer_is_left_to_the_client(self):
        Server.replies[:] = [""] * 6
        self.work([("fire#1", "Gr. &?;.", {"1": ITEMS["2"]})], "-m", f"openai:a/b@{self.url}")
        self.assertEqual(len(Server.asked), 3)  # the attempts of llm7shi, once

    def test_output_directory_and_limit_of_the_run(self):
        places = [(f"fire#{n}", "Gr. &?;.", {"1": ITEMS["2"]}) for n in range(5)]
        model = f"llama.cpp:m@{self.url}"
        folder = self.folder / "trial"
        options = ("-o", str(folder), "-m", model)
        Server.replies[:] = ['{"1": "πῦρ"}'] * 5
        one = ask.estimate(*places[0])
        self.work(places, *options, "--max-tokens", str(one - 1))
        self.assertEqual(len(Server.asked), 0)
        # each request uses 12 tokens, and the next one is expected to take `one`
        self.work(places, *options, "--max-tokens", str(one + 12))
        self.assertEqual(len(Server.asked), 2)
        path = folder / "run.jsonl"
        with path.open("a") as f:
            f.write('{"id": "fire')  # an interrupted run
        self.work(places, *options)
        done = ask.read_done(path)
        self.assertEqual((len(Server.asked), len(done)), (5, 5))
        self.assertEqual(done["fire#4"]["usage"]["total_tokens"], 12)
        for other in (["-m", model, "--no-think"], ["-m", f"llama.cpp:n@{self.url}"]):
            with self.assertRaises(SystemExit):
                self.work(places, "-o", str(folder), *other)

    def test_progress_counts_what_is_open(self):
        places = [(f"fire#{n}", "Gr. &?;.", {"1": ITEMS["2"]}) for n in range(6)]
        options = ("-m", f"llama.cpp:m@{self.url}")
        path = self.folder / "llama.cpp_m" / "run.jsonl"
        Server.replies[:] = ['{"1": "πῦρ"}'] * 6
        self.assertIn("--- (1/1) fire#0 (used: 0) ---", self.work(places, *options, "--limit", "1"))

        original = ask.ask

        def ask_while_another_run_writes(client, i, text, items):
            row = original(client, i, text, items)
            if i == "fire#1":
                with path.open("a") as f:
                    f.write(json.dumps(row | {"id": "fire#2"}) + "\n")
            return row

        with mock.patch.object(ask, "ask", ask_while_another_run_writes):
            out = self.work(places, *options, "--limit", "4", "--max-tokens", "10K")
        heads = [x for x in out.splitlines() if x.startswith("--- (")]
        self.assertEqual(
            heads,
            [
                "--- (1/4) fire#1 (used: 0/10,000) ---",
                "--- (2/4) fire#2 (used: 12/10,000): skipped, already answered ---",
                "--- (3/4) fire#3 (used: 12/10,000) ---",
                "--- (4/4) fire#4 (used: 24/10,000) ---",
            ],
        )
        self.assertIn("--- (1/1) fire#5 (used: 0) ---", self.work(places, *options, "--limit", "4"))
        self.assertEqual(len(Server.asked), 5)

    def test_token_count(self):
        self.assertEqual(
            [ask.token_count(x) for x in ("10,000", "10K", "8.5m")], [10000, 10000, 8500000]
        )
        with self.assertRaises(argparse.ArgumentTypeError):
            ask.token_count("many")

    def test_usage_of_other_models_only_on_request(self):
        places = [(f"fire#{n}", "Gr. &?;.", {"1": ITEMS["2"]}) for n in range(5)]
        model = f"llama.cpp:m@{self.url}"
        Server.replies[:] = ['{"1": "πῦρ"}'] * 5
        out = self.work(places[:2], "-m", model)
        self.assertIn("Total Usage", out)
        self.assertEqual(self.usage(), [])
        self.work(places, "-m", model, "--save-usage")
        self.assertEqual([u["total_tokens"] for u in self.usage()], [36])
        self.assertEqual(len(ask.read_done(self.folder / "llama.cpp_m" / "run.jsonl")), 5)


class Judge(unittest.TestCase):
    def test_only_a_listed_reading_fits(self):
        items = {"1": ("choice", "sð", "sð | sð_ | s_ð", "-")}
        shown = ask.prompt("sooth", "AS. «sð», for sanð; Gr. &?; true.", items)
        self.assertIn("AS. ⟦1⟧, for sanð; Gr. _ true.", shown)
        self.assertIn('"sð" or "sð_" or "s_ð"', shown)
        self.assertTrue(ask.fits(items["1"], "s_ð", False))
        self.assertFalse(ask.fits(items["1"], "sōð", False))
        self.assertEqual(ask.headword("sooth#1/2"), "sooth")


if __name__ == "__main__":
    unittest.main()
