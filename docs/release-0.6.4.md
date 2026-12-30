# Community v0.6.4 release checklist

Keep enterprise implementation in the private repository. This checklist is for a candidate, with publication pending.

## Runtime files and installation

- [ ] Check git status, including staged files. Keep generated artifacts, credentials, machine addresses, labels and private inventories out of the commit. Review custom filenames manually.
- [ ] Confirm git ls-files openvals/reporting/outputs returns nothing. Existing local PNGs should remain on disk after applying the update.
- [ ] Generate a benchmark with default output. Check ~/.openvals/reports/report.html and its relative charts/ folder. Verify explicit output paths still work.
- [ ] Check a clean install, editable install, uninstall and reinstall from outside the repository. Confirm openvals.__file__ resolves to __init__.py. Preserve any old user charts before relocating stale site-packages directories.
- [ ] Verify ordinary scan makes no Chroma or Qdrant requests. Run the empty Chroma demo and a real Qdrant instance including a populated collection. Confirm failures remain visible without leaking payloads.
- [ ] Review independent held-out human labels and probability provenance before making reliability claims. Document sample size, class balance and limitations.
- [ ] Run python3 -m pytest -q tests and inspect skipped optional dependencies.
- [ ] Update package and CLI versions together, document changes and confirm v0.6.4 is unused.
- [ ] Build in a fresh checkout with python3 -m build. Run python3 scripts/check_release.py and python3 -m twine check dist/* before tagging. Inspect archive contents for project-specific private files.
- [ ] Review the exact commit and obtain release approval before pushing a tag. The publish workflow checks both archives before PyPI upload.
- [ ] Verify the installed PyPI version and CLI commands in a clean environment.

The artifact check covers known paths and filenames. It cannot identify every secret in arbitrary files. Git ignore rules do not purge earlier commits or previously published packages.

## Live vector validation evidence

- [x] Chroma 0.6.3 and Qdrant 1.13.6 on local HTTP servers. Each progressed from zero collections to one, three records, three dimensions, cosine distance and three expected top-1 results. Populated CLI snapshots passed. The Chroma fixture shut down and the temporary Qdrant collection was removed.
- [ ] Confirm the Docker-managed job completes on the release runner. Local Qdrant was started separately because the test workspace lacked Docker socket access.
