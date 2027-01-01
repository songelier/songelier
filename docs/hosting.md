# Hosting Songelier

What to know when you run an instance, beyond starting the image.

A private network, such as a tailnet, is the safest place for it. An instance with a public address needs a mail server (see Email) and HTTPS. Have every instance copied to somewhere else as well, music included: the app doesn't do that itself (see Backups).

## One household, one instance

An instance is for one household (ADR-0008). To host for another, run another: a container, network, volumes, secret and address of its own, sharing nothing but the image. The script `instances/songelier-instances` does that. It needs Docker with Compose, and the file next to it, `compose.yaml`, which locks the container down. Clone this repo on the server, or copy that folder.

```
songelier-instances create smith --admin anna --address https://music.example.com
```

This makes the instance and prints an invite link for Anna, its first Admin. What belongs to your server you set up yourself: the web address, HTTPS and the reverse proxy, a firewall, and how much disk each instance may use.

### Where things are

Each instance has a folder in `/srv/songelier` (or in `SONGELIER_INSTANCES`):

| File | |
|---|---|
| `settings.env` | Its settings, with the secrets among them. `create` adds a secret key, and the address if you give one |
| `version` | The version it runs |
| `compose.override.yaml` | Only if your server needs it: what to add to the Compose file, such as other folders or limits |

Settings and an override can be there before you run `create`. An instance with a mail server needs that, and an email address for its Admin:

```
mkdir -p /srv/songelier/smith && chmod 700 /srv/songelier/smith
nano /srv/songelier/smith/settings.env      # SONGELIER_SMTP_HOST and so on, see Email
songelier-instances create smith --admin anna --email anna@example.com --address https://music.example.com
```

Put a value with a `$` or `#` in it between single quotes. With `TZ=Europe/London` the nightly backup runs at 03:30 there, rather than in UTC. After changing settings, run `songelier-instances compose smith up --detach`.

Docker keeps the files in volumes, unless the override says otherwise. This one keeps the music on a network share. The folder there must belong to user 10001. With `nocopy` Docker leaves its permissions alone; otherwise it tries to change them, which the share refuses, and the instance doesn't start.

```yaml
services:
  app:
    volumes:
      - type: volume
        source: music
        target: /music
        volume:
          nocopy: true
volumes:
  music:
    driver_opts:
      type: nfs
      o: addr=192.0.2.10,rw,nfsvers=4
      device: ":/volume1/smith"
```

### The reverse proxy

Each instance is on a Docker network of its own, called `songelier-smith` here, and publishes no port. Let the proxy's container join that network, and send the instance's address to `http://songelier-smith:8000`. The app trusts whatever is on that network to say where visitors come from, so put nothing else on it. See also HTTPS and Logs.

### Updating

```
songelier-instances update
```

This updates every instance to the newest version, one at a time. Each is stopped, has its database backed up, and starts again. If the new version doesn't start, the old one and its database are put back, and the script stops there. With names it updates only those, and with `--version 0.2.0` to that version. Update the script itself first (`git pull`). Old images stay until you run `docker image prune --all`.

**Security fixes reach an instance only this way,** also those for Debian and ffmpeg, which are part of the image. The published image is checked every week, and gets a new version when there are serious problems with a fix. So update regularly, and an instance with a public address at least every week. To have the server do it, put this in `/etc/cron.d/songelier`, at a time when nobody listens:

```
MAILTO=you@example.com
30 4 * * 1 root /opt/songelier/instances/songelier-instances update
```

An update that fails is put back, and the mail shows what went wrong. If the server can't send mail, look at `songelier-instances list` now and then.

Images come from `ghcr.io/songelier/songelier`, which anyone can pull without logging in.

### Removing

```
songelier-instances remove smith --save smith.tar
```

This deletes the instance with everything in it, also music on a network share, after you type its name. With `--save` it first saves a copy of the music, the database, the Inbox and the backups. The secret key isn't in there. Then take the instance out of the proxy's setup, as its network is gone.

## The first Admin

There is no signup page. `create` makes the first Member, who is always an Admin. Without the script, do it once the container runs:

```
docker compose exec app songelier create-member <name>
```

With a mail server (see Email), add `--email <address>`. It prints an invite link, with which that person chooses their own password. It works once, for 7 days. Set `SONGELIER_PUBLIC_ADDRESS` to the address people use (such as `https://music.example.com`) to get whole links; otherwise put it in front yourself. Everyone else is added on the Members page, which gives a link to send them.

An Admin who is locked out gets a new link with `songelier reset-password <name>`, also when an invite link has expired or mail doesn't work.

## The secret key

Phone apps log in with API keys, which are stored encrypted. That takes a secret of your own, in `SONGELIER_SECRET_KEY`. Without it phone apps are off, and the rest works. `songelier-instances create` makes one. Without the script, `compose.yaml` reads settings from a file called `.env` beside it; this adds a secret to it:

```
echo "SONGELIER_SECRET_KEY=$(openssl rand -base64 32)" >> .env
```

- **Keep it with the server's setup,** somewhere you can get it back from, and not in the folder with the backups: whoever has both can read the API keys.
- **Each instance has its own.**
- **With another secret the API keys stop working.** Everyone then makes new ones in Settings. If you lose it, nothing else is lost.
- **Each Member can have up to 20 keys.** `SONGELIER_MAX_API_KEYS` sets another number, at least 1. Keys over it keep working, but their Member makes no more until they have revoked enough.
- **API keys from before this version** are encrypted when the app first starts with the secret, and keep working. Backups from before still hold them readable, until the nightly backups have replaced them (14 nights, unless you changed that). Delete copies that you keep elsewhere, or have everyone make new keys.

## Email

With a mail server, logging in takes a code sent by email as well as the password, Members who forget their password get a link by mail, and Admins can have invite links mailed. Songelier mails nothing else (ADR-0009).

On a private network it is optional: without one, a password is enough, and Admins pass links on themselves. **An instance with a public address needs it.** Set these:

| Setting | Value |
|---|---|
| `SONGELIER_PUBLIC_ADDRESS` | The address people use, such as `https://music.example.com`. The links in mails start with it |
| `SONGELIER_SMTP_HOST` | The mail server |
| `SONGELIER_MAIL_FROM` | The sender, such as `Songelier <music@example.com>` |
| `SONGELIER_SMTP_USERNAME`, `SONGELIER_SMTP_PASSWORD` | The login, if it needs one |
| `SONGELIER_SMTP_SECURITY` | `starttls` (the default), `tls`, or `none` for a mail server on your own network that takes no login |
| `SONGELIER_SMTP_PORT` | Only if it isn't the usual 587, 465 or 25 |

Give each instance a mail account of its own, or at least a password of its own that you can withdraw: whoever gets into the container can read it. Most mail services only take mail from a sender address that belongs to the account.

Every Member then needs an email address. When you add mail to an instance in use:

1. Have everyone save their address in Settings first, or add it for them on the Members page. Whoever is logged in stays so, and the app asks them to confirm the address.
2. Restart with the settings above, and confirm your own address in Settings. That also shows whether mail works, while you are still logged in.
3. A Member who was logged out and has no address can't log in until an Admin adds one.

While mail doesn't work, nobody can log in with a password. An Admin who is logged in can make a link for someone on the Members page, which lets them in without a code, and `songelier reset-password <name>` does the same on the server.

The mailbox is the key to an account: reset links and codes both go there. So it needs a good password of its own.

## Discover

Discover finds music that its artists share under Creative Commons licences, to hear and download into a Member's Inbox (ADR-0013). It finds it on [Jamendo](https://www.jamendo.com), and is off until you give the instance a Jamendo client id of its own:

1. Register an application at [devportal.jamendo.com](https://devportal.jamendo.com). Reading is enough. Jamendo asks for one per application, not to be shared: give each instance its own.
2. Set `SONGELIER_JAMENDO_CLIENT_ID` to its client id, in `.env` like the secret key, and restart.

Downloads follow what Jamendo allows for each song, and land in the Inbox like an Import. But Jamendo's API terms also ask applications not to offer "an offline access to the content", and downloading into your music is that. Read [the terms](https://devportal.jamendo.com/api_terms_of_use) and decide for your household; without a client id, nothing goes to Jamendo.

### Other sources

Discover can also find music through a source of your own: a Python package that names it in the entry point group `songelier.discover_sources` (ADR-0014). The published image has none. To add one, build an image on top of it, with a `Dockerfile` in the package's folder:

```dockerfile
ARG VERSION=latest
FROM ghcr.io/songelier/songelier:${VERSION} AS songelier

FROM python:3.15-slim AS package
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/
COPY . /src
RUN uv pip install --no-deps --target /package /src

FROM songelier
COPY --from=package /package /app/.venv/lib/python3.15/site-packages/
```

Build it for each version of Songelier, with the same tag: `docker build --build-arg VERSION=0.5.0 -t <your repository>:0.5.0 .`. The instances script takes it from there with `SONGELIER_REPOSITORY=<your repository>`. `--no-deps` leaves out the package's dependencies, as Songelier is there already: a package that needs more has to install it as well. The package reads its own settings, from the instance's `.env`, and when it starts, the log says "Discover also finds music on" and the source's name.

What such a source reaches, and what its terms allow, Songelier can't check: that is yours to weigh.

## A Watched folder

When another program fills a folder with music, such as Lidarr, Songelier can bring in what arrives there by itself (ADR-0012). It looks through the folder every 15 minutes, and copies what is new into its own music folder: the music is then stored twice. It never changes anything in that folder, so mount it read-only, in the instance's `compose.override.yaml`:

```yaml
services:
  app:
    volumes:
      - /srv/lidarr/music:/watched:ro
```

| Setting | Value |
|---|---|
| `SONGELIER_WATCHED_FOLDER` | Where the folder is in the container, `/watched` here |
| `SONGELIER_WATCH_MINUTES` | How often to look, if not every 15 minutes |

What comes in joins the Collection and nobody's Library, as a Migration without a Member does. Albums whose tags would put songs in the wrong place wait in the Inbox of the first Admin, and every look that brought something in has a report among the Migration reports. A file is brought in once it hasn't changed for two minutes, and again when it changes. When the program replaces a song's file with a better one, the song gets that file, unless someone has edited it into another song in Songelier.

User 10001 needs to be able to read the folder. An empty folder is taken for a share that is away, and nothing happens until it is back.

## The container

`instances/compose.yaml` locks the container down: a read-only image, no capabilities, no way to gain privileges, and limits on memory, CPU, processes and the log. Keep all of that if you use a setup of your own. `.github/check-image.sh` starts the image that way and checks that the app works; CI runs it on every push.

- **User:** the app runs as user and group 10001. New Docker volumes get the right owner by themselves. A folder or network share that you mount must be writable for that user. If you mount folders of your own for every instance, better give each instance a different user too, with `user:` in its override.
- **Storage:** the app writes to `/music`, `/data`, `/inbox`, `/transcode-cache`, `/backups` and `/tmp`, and nothing else. `/data` holds the database and must be a local disk, not a network share (ADR-0004). `/tmp` must be on disk too, not in memory: uploads arrive there first, and an Import may be 10 GB (`SONGELIER_MAX_IMPORT_GB`).
- **Size:** uploads stop when a disk has less than 1 GB free, but Docker doesn't limit how large a volume grows. When instances share a disk, give each a file system or dataset with a quota, or one can fill it for all.
- **Network:** the app needs to be reached by the reverse proxy and by nothing else, so publish no port on a server. Give each instance a network of its own with the proxy, so that instances can't reach each other. The script does both.
- **Outgoing:** the cover search goes to `musicbrainz.org`, `coverartarchive.org` and `archive.org` (ADR-0006), Discover to `api.jamendo.com`, `usercontent.jamendo.com` and `*.storage.jamendo.com` if you set it up (ADR-0013), and wherever sources of your own go (ADR-0014), and mail to your mail server, if you set one. Nothing else goes out. Block the rest if you can, and at least your home network and the server itself: a container can reach those by default. With `SONGELIER_COVER_SEARCH=false` there is no cover search: "Find cover…" isn't offered, a cover can still be chosen from the computer, and nothing goes out apart from mail.

## Backups

Every night at 03:30 the app saves a copy of the database in `/backups`, and keeps the newest 14. Those are on the same server, and **the music isn't in them.** Copying an instance to somewhere else is a job for whatever backs up the rest of your server. For each instance it has to copy:

| What | Where | |
|---|---|---|
| Music | the volume `songelier-smith_music` | The app makes no copies of it |
| Database | the volume `songelier-smith_backups` | Not `songelier-smith_data`: a copy of a database in use can be broken. Run your backup some time after 03:30 |
| Inbox | the volume `songelier-smith_inbox` | Uploads that nobody has added to the Collection yet |
| Settings | the folder `/srv/songelier/smith` | It has the secret key. Keep it apart from the copies of the database, as whoever has both can read the API keys |

- **Where volumes are:** Docker keeps them in `/var/lib/docker/volumes/<volume>/_data`, which only root can read. Check that your backup takes that folder along, as many leave it out. If an override keeps the music on a network share or in a folder of yours, copy that instead.
- **Keep older versions too,** not just the newest copy. Otherwise a song that is deleted or damaged today is gone from the copy tomorrow.
- **Encrypt what leaves the server,** and keep the copies of different households apart.
- **The transcode cache can be left out.** The app fills it again.

### Restoring

This brings back a whole instance on a server where it no longer is. Try it once before you need it (see below).

You need the instance's settings folder, and a folder with the copies in `music`, `inbox` and `backups`, here `/restore/smith`. Use copies from the same night if you can. **If the music is on a network share that is still fine,** leave `music` out of step 3.

1. Put the settings back in `/srv/songelier/smith`: `settings.env`, `version`, and `compose.override.yaml` if it had one.
2. Make its network and its empty volumes:

   ```
   docker network create songelier-smith
   songelier-instances compose smith create
   ```

3. Copy the files in. The app's own user does it, so they get the right owner:

   ```
   sudo tar -C /restore/smith -cf - music inbox backups |
     songelier-instances compose smith run --rm --no-TTY app tar -C / --no-overwrite-dir -xf -
   ```

4. Put the newest copy of the database in its place:

   ```
   songelier-instances compose smith run --rm app \
     sh -c 'cp "$(ls /backups/songelier-*.db | tail -n 1)" /data/songelier.db'
   ```

5. Start it, and let the reverse proxy join its network again:

   ```
   songelier-instances compose smith up --detach --wait
   ```

Everybody can log in as before, and phone apps keep working if the secret key is the same. What happened after the copy was made is lost. Play a few songs to see that the music is all there.

A file made by `remove --save` has the same folders, and the database as it was at the end. Step 3 is then `songelier-instances compose smith run --rm --no-TTY app tar -C / --no-overwrite-dir -xf - < smith.tar`, and step 4 isn't needed. The settings aren't in that file, so keep those yourself.

**If only the database is broken,** stop the instance, put a copy from before the trouble in its place, and start it again:

```
songelier-instances compose smith stop
songelier-instances compose smith run --rm app ls /backups
songelier-instances compose smith run --rm app \
  sh -c 'rm -f /data/songelier.db-*; cp /backups/songelier-2026-01-31_033000.db /data/songelier.db'
songelier-instances compose smith up --detach --wait
```

**To try a restore,** use another name in every step, such as `smith-test`, and remove that instance afterwards. Two things to change in its settings folder first:

- Leave out `compose.override.yaml` if it says where the music is. Otherwise the trial writes to the real music, and removing the trial deletes it.
- Take `SONGELIER_SMTP_HOST` out of `settings.env`, so that the trial mails nobody.

## Logs

Phone apps send their login in the address of every request under `/rest`: the API key itself, or a token that works just as well. Songelier leaves these out of its own log. A reverse proxy in front of it sees the same addresses, so **turn its access log off for `/rest`, or make it leave out the query** (everything after the `?`). The same goes for anything else that records addresses, such as a monitoring service.

Failed logins are in the log with the address they came from, so that you can be alerted or block it:

```
Failed login: anna, from 203.0.113.9
Login refused after too many failed ones: anna, from 203.0.113.9
```

## Wrong passwords

After 5 wrong passwords in 15 minutes, a browser has to wait. One where a Member has logged in before is only held up by its own mistakes, so nobody elsewhere can keep them out of it. All other browsers are also limited per address, and together to 100 wrong passwords a day for one username. While someone is guessing, a Member on a new device may have to wait, or get in with a reset link, which has no such limit.

New passwords need 10 characters, and can't be ones that many people use. The app checks that against a list of its own, and sends no password anywhere.

## HTTPS

Serve the app over HTTPS, at an address of its own (not under a path). The login cookie only works over HTTPS, except on `localhost`. The reverse proxy must pass on the `Host` header unchanged: the app compares it with where a request says it comes from, to keep other sites from acting for a Member.

Tell the app which address the proxy has, with `FORWARDED_ALLOW_IPS`; the script does that by itself. It then sees each visitor's own address. Without it all visitors look like one, and wrong passwords from one of them can keep everybody from logging in on a new device.

The app sends its own security headers, a Content-Security-Policy among them. Don't let the proxy replace them.
