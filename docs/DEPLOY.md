# Publishing the read-only demo

The demo runs the Docker image with `NEXUS_READ_ONLY=1`: visitors can fail
assets and ask for upgrade plans, but cannot create or change scenarios.

## Steps (Render, free plan)

1. Push this repository to GitHub and wait for the tests to pass.
2. Sign up at https://render.com with your GitHub account.
3. Choose **New**, then **Blueprint**, and give Render access to this
   repository. A private repository works.
4. Check that it lists one service, `nexus-demo`, on the **free** plan, then
   apply. The first build takes several minutes.
5. Open the `onrender.com` address shown for the service.

Later pushes redeploy it once the GitHub tests pass.

## Editing the online demo (owner only)

1. In Render, open `nexus-demo`, then **Environment**.
2. Add `NEXUS_EDIT_PASSWORD` with a password of 12 or more characters (letters,
   numbers and symbols). Do not reuse one, and never put it in the repository.
3. Save and let the service redeploy.
4. In the dashboard, under **Edit scenario**, enter the password and press
   **Unlock**. Reloading the page locks it again.

Visitors can see scenarios you create but cannot change them. The free plan
loses them whenever the server sleeps, restarts or redeploys. After five wrong
passwords in a minute, unlocking pauses for everyone for a minute.

## What to expect on the free plan

- The server sleeps after 15 idle minutes, and the next visit takes about a
  minute to wake it. Open the link a few minutes before showing it to anyone.
- It has 0.1 CPU, so the first upgrade search for a setting is slow. The answer
  is then saved until the server sleeps or restarts.
- On the `large` scenario the search will probably hit the time limit and show
  a partial plan.
- Only one new search runs at a time.

Limits change, so check https://render.com/docs/free before relying on them.
