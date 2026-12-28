# Putting the site online

**Cost:** $0. Checked 2026-12-26: Neon's free plan has 1 GB of storage and our database is 10 MB (measured 2026-12-28). Vercel's Hobby plan is free, but only for
personal, non-commercial use. If this ever earns money, it needs a paid plan or another host.

```
Your Mac: all filings, all countries  ──►  Neon: two tables, 3 countries ──►  Vercel: the website
          (insider.send, owner login)                      (site_reader login, can only read)
```

Button names come from Neon's and Vercel's guides. Steps marked † are not in the pages I read, so the wording there may differ.

## 1. Put your work on GitHub
**First:** open a terminal in this folder. Commit and push everything, including `web/` and `.github/`.
**You should see:** on GitHub, the **Actions** tab shows "Tests" with two jobs, `python` and `website`. Both go green in a few minutes (an estimate).

## 2. Create the database
**First:** sign in at neon.com. You create the account yourself.
**Do:** create a project † named `insider-clusters`, in a US East region if offered (Vercel runs in the US East by default †).
**You should see:** the project's page, with a **Connect** button.

## 3. Create a login that can only read
**First:** open **SQL Editor** in that project, on the `main` branch. Make up a password in your password manager: 24 letters and numbers, no symbols
(symbols can break the address in step 5).
**Do:** paste this, put your password between the quotes, and run it.

```sql
CREATE ROLE site_reader LOGIN PASSWORD 'PUT-YOUR-PASSWORD-HERE';
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO site_reader;
```

| Line | What it does |
|---|---|
| 1 | Makes a new login called `site_reader`. The website will use it |
| 2 | Says "any table I create here from now on, `site_reader` may read". It gives no right to change or delete |

It deletes nothing and touches no data. To undo it: `ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT ON TABLES FROM site_reader;`,
then `DROP OWNED BY site_reader;`, then `DROP ROLE site_reader;`.
**Run it before step 4.** It only covers tables made afterwards.
**You should see:** a success message and no red error.

## 4. Send the clusters
**First:** in Neon, press **Connect**. Leave the owner role selected and copy the connection string. Open `.env` in this folder.
**Do:** add these two lines, with your string between the quotes. `.env` is never uploaded to GitHub.

```
ONLINE_DATABASE_URL="postgresql://...the owner string from Neon..."
ONLINE_MARKETS="US,CA,NG"
```

Then run:

```bash
uv run --env-file .env python -m insider.send
```

| Part | What it does |
|---|---|
| `uv run` | Runs Python with this project's packages |
| `--env-file .env` | Loads your settings, including the address above |
| `python -m insider.send` | Creates the `clusters` and `companies` tables on Neon if missing, empties them, and fills them with the countries in `ONLINE_MARKETS` |

It only replaces those two online tables. Nothing on your Mac is deleted. If it fails halfway, the online tables stay as they were.
**You should see:** `Sent 1414 clusters: US, CA, NG` (the number on 2026-12-28).

## 5. Put the website online
**First:** sign in at vercel.com with GitHub. In your password manager, copy the Neon string from step 4 and change two parts: the name before the
first `:` becomes `site_reader`, and the password after it becomes the one from step 3. Leave the rest alone.
**Do:**
1. **Create New**, then **Project**. Press **Import** beside `InsiderBuyer`.
2. Beside **Root Directory** press **Edit** and choose `web`.
3. Add an environment variable †: name `DATABASE_URL`, value your `site_reader` string, type **Secret**.
4. Press **Deploy** †.

**You should see:** a finished build and a `.vercel.app` address.

## 6. Check it
- The home page shows the skyline. The tabs say **United States**, **Canada** and **Nigeria**.
- `/nigeria` lists Nigerian companies, and a notice link opens the exchange's document.
- Open one company and click **Filing**. It opens on sec.gov.

## Keeping it fresh
`insider.update` now also sends the new list whenever it changes. The site picks it up within about an hour. With the hourly job off, the site
simply stays as it was at the last update.

**To take the site down:** delete the project in Vercel. Your Mac and Neon keep everything.

## Nigeria: on or off
Read on 2026-12-26: [the exchange's terms](https://ngxgroup.com/terms-and-conditions/) forbid collecting data from its site automatically, and
republishing, aggregating or displaying its content, without written permission. Whether they cover every public notice is a question for a lawyer.
Since 2026-12-28 Nigeria is included online. To take it off, set `ONLINE_MARKETS="US,CA"` and run step 4's command again. Its tab and pages disappear within about an hour.
