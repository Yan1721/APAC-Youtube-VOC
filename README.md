# APAC YouTube VOC collector

This is the first deployable backend version based on `Untitled1.ipynb`.

## Included
- Preserves the seven channels and multilingual keyword filters from the notebook.
- Discovers uploads from each channel's uploads playlist.
- First run: discovers relevant videos from `2026-06-21` onward. The initial-backfill flag is set only after a channel scan succeeds, so a failed first scan retries the historical window.
- Later runs: scans a rolling 14-day upload window to catch newly published videos.
- Fetches top-level comments and paginates all replies.
- Stores channel, video, comment and run-state records in Supabase using upserts.
- Weekly GitHub Actions schedule: Monday 09:00 Singapore time; manual run is also available.

## Important limitations / behavior
- YouTube API does not provide a `publishedAfter` filter for `commentThreads.list`; the script pages newest-first and stops after reaching the stored timestamp watermark.
- To detect newly added replies, this version audits reply counts for threads in the most recent 90 days. It does not continuously re-fetch all replies on older threads.
- API quota can be exhausted on large backfills. If that happens, the workflow fails and can be rerun; database upserts prevent duplicate comment IDs.
- The first run is a historical backfill and may take multiple runs if the channel/video volume is large.
- No translation, sentiment tagging, product classification or insight generation is included yet. Those are downstream analysis tasks.
- The dashboard is not connected to these tables yet.

## Setup
1. Create a Supabase project.
2. Open Supabase SQL Editor and run `supabase_schema.sql`.
3. In the GitHub repository, open Settings -> Secrets and variables -> Actions -> New repository secret. Add:
   - `YOUTUBE_API_KEY`
   - `SUPABASE_URL` (Project URL, e.g. `https://xxxx.supabase.co`)
   - `SUPABASE_SERVICE_ROLE_KEY` (server-side service role key; never put it in frontend code)
4. Copy this project's files into the root of your `APAC-Youtube-VOC` repository, preserving `.github/workflows/weekly-collection.yml`.
5. Open GitHub Actions -> APAC YouTube VOC collector -> Run workflow for the first manual test.
6. Check Supabase tables `channels`, `videos`, `comments`, `video_states`.

## Change collection scope
Edit `collector/config.py`. Keep country values as the channel's assigned country; they are not inferred from commenter location.
