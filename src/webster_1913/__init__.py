"""Webster 1913 with its etymologies and pronunciations repaired.

- The build: sources, repair, tsv, jsonl. It makes the files of a release from #29765 and data/
- The analysis: all steps that found out what is in data/. They work in work/, with their own tables and names, and are kept
  to show how it was done. Some of their input is not in the repository

The build uses some modules of the analysis: single, segment, links and langs, and functions of fill, patch and pron_table.
"""
