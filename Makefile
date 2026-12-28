# make text     make work/webster-1913.txt; #29765 is downloaded if it is missing
# make tsv      write the tables of pronunciation/ and etymology/ from work/webster-1913.txt after it was corrected
# make dist     make the files of a release in work/dist/
# make test     run the tests

PYTHON = python3
TEXT = work/webster-1913.txt
ZIP = zip -9 -X -j -q

.PHONY: text tsv dist test

text: $(TEXT)

work/pg29765.txt:
	$(PYTHON) scripts/fetch.py

work/placeholder.txt: work/pg29765.txt data/places.tsv scripts/placeholder.py
	$(PYTHON) scripts/placeholder.py

work/pronunciation.txt: work/placeholder.txt $(wildcard pronunciation/*.tsv) scripts/fill.py
	$(PYTHON) scripts/fill.py pronunciation

$(TEXT): work/pronunciation.txt $(wildcard etymology/*.tsv)
	$(PYTHON) scripts/fill.py etymology

# A table that is newer than the text was edited, and would be overwritten
tsv: work/placeholder.txt
	mkdir -p pronunciation etymology
	@new=$$(find pronunciation etymology -name '*.tsv' -newer $(TEXT)); if [ -n "$$new" ]; then \
		echo "newer than $(TEXT):" $$new; \
		echo 'If you edited the tables, run `make text`. If not, run `touch $(TEXT)` first'; exit 1; fi
	$(PYTHON) scripts/extract.py
	touch $(TEXT)

dist: $(TEXT)
	$(PYTHON) scripts/dist.py
	rm -f work/dist/*.zip
	$(ZIP) work/dist/webster-1913-txt.zip work/dist/webster-1913.txt docs/RELEASE.txt LICENSE
	$(ZIP) work/dist/webster-1913-tsv.zip work/dist/pronunciation.tsv work/dist/etymology.tsv docs/RELEASE.txt LICENSE
	cd work/dist && sha256sum *.zip webster-1913.txt *.tsv | tee SHA256SUMS

test:
	$(PYTHON) -m unittest discover -s tests
