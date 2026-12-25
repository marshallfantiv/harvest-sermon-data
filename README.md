# Harvest sermon data

A small list of Scripture references and series numbers for recent sermons from Harvest Baptist
Church in Rock Hill, South Carolina. The church's app reads `sermons.json`.

An hourly GitHub Actions job reads the church's sermons from the SermonAudio API and saves only
details that are already public on SermonAudio. Unpublished sermons are left out.

## The API key
The key is stored as an Actions secret named `SERMONAUDIO_API_KEY`
(Settings → Secrets and variables → Actions). **Never add it to a file here: this repository is public.**

## Checks
Run the tests with `python3 -m unittest`. To update the list right away, open
Actions → Update sermon details → Run workflow.
