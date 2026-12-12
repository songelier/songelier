# Hosting Songelier

What to know when you run an instance, beyond starting the image.

**The app isn't ready for a public address yet.** Until [the login is hardened](https://github.com/songelier/songelier/issues/6), keep it on a private network such as a tailnet.

## One household, one instance

An instance is for one household (ADR-0008). To host for another, run another: a container, network, volumes and address of its own, sharing nothing but the image.

## The first Admin

There is no signup page. Once the container runs, make the first Member, who is always an Admin:

```
docker compose exec app songelier create-member <name>
```

With a mail server (see Email), add `--email <address>`. It prints an invite link, with which that person chooses their own password. It works once, for 7 days. Set `SONGELIER_PUBLIC_ADDRESS` to the address people use (such as `https://music.example.com`) to get whole links; otherwise put it in front yourself. Everyone else is added on the Members page, which gives a link to send them.

An Admin who is locked out gets a new link with `songelier reset-password <name>`, also when an invite link has expired or mail doesn't work.

## The secret key

Phone apps log in with API keys, which are stored encrypted. That takes a secret of your own, in `SONGELIER_SECRET_KEY`. Without it phone apps are off, and the rest works. `compose.yaml` reads settings from a file called `.env` beside it; this adds a secret to it:

```
echo "SONGELIER_SECRET_KEY=$(openssl rand -base64 32)" >> .env
```

- **Keep it with the server's setup,** somewhere you can get it back from, and not in the folder with the backups: whoever has both can read the API keys.
- **Each instance has its own.**
- **With another secret the API keys stop working.** Everyone then makes new ones in Settings. If you lose it, nothing else is lost.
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

## The container

`compose.yaml` shows how to lock the container down: a read-only image, no capabilities, no way to gain privileges, and limits on memory, CPU and processes. Keep all of that in your own setup. `.github/check-image.sh` starts the image that way and checks that the app works; CI runs it on every push.

- **User:** the app runs as user and group 10001. New Docker volumes get the right owner by themselves. A folder or network share that you mount must be writable for that user. Instances on the same server are better off with a different user each, set with `user:`, and folders that belong to it.
- **Storage:** the app writes to `/music`, `/data`, `/inbox`, `/transcode-cache`, `/backups` and `/tmp`, and nothing else. `/data` holds the database and must be a local disk, not a network share (ADR-0004). `/tmp` must be on disk too, not in memory: uploads arrive there first, and an Import may be 10 GB (`SONGELIER_MAX_IMPORT_GB`).
- **Size:** uploads stop when a disk has less than 1 GB free, but Docker doesn't limit how large a volume grows. When instances share a disk, give each a file system or dataset with a quota, or one can fill it for all.
- **Network:** the app needs to be reached by the reverse proxy and by nothing else, so publish no port on a server. Give each instance a network of its own with the proxy, so that instances can't reach each other.
- **Outgoing:** the cover search goes to `musicbrainz.org`, `coverartarchive.org` and `archive.org` (ADR-0006), and mail to your mail server, if you set one. Nothing else goes out. Block the rest if you can, and at least your home network and the server itself: a container can reach those by default.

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

Tell the app which address the proxy has, with `FORWARDED_ALLOW_IPS`. It then sees each visitor's own address. Without it all visitors look like one, and wrong passwords from one of them can keep everybody from logging in on a new device.

The app sends its own security headers, a Content-Security-Policy among them. Don't let the proxy replace them.
