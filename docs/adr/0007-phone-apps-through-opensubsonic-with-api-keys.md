# Phone apps through OpenSubsonic, logging in with API keys

The family listens mostly on iPhones, and v1 kept playback in the browser only. Rather than building a native app, the server speaks OpenSubsonic, the community's continuation of the Subsonic API, so finished iPhone apps (such as Nautiline or SubSonify) can play the family's music with CarPlay, lock-screen controls and offline downloads. This widens v1's scope on purpose: phone apps may now download music for offline listening, and native apps are welcome as long as they are someone else's.

Phone apps log in with API keys, never with the Member's password. A Member makes a named key in Settings, sees it once and pastes it into the phone app. Apps that support the OpenSubsonic `apiKeyAuthentication` extension send it as `apiKey`. None of the open source iPhone apps on the App Store offer that yet, so a key also works as the password, with the Member's username, whether the app sends it as it is or as the classic token, `md5(key + salt)`. Checking a token needs the key itself, so keys can't be hashed. They are stored encrypted (see below). A key gives no more than its Member has in the web app, and can be revoked in Settings. The Member's password stays an argon2 hash and is refused by the API. Keys don't expire; they are revoked by the Member, by an Admin, by an Admin resetting the Member's password, or by removing the Member. A Member changing their own password keeps their keys, so phones keep working.

A key acts as its Member, with exactly what that Member may do in the web app. Importing, the Inbox, editing tags, deleting from the Collection and managing Members stay in the web app, where they have their warnings and confirmations. The API is served under `/rest` from the same server, so it is reachable wherever the rest of the app is.

## API keys are encrypted (2026-12-12)

At first the keys were stored readable, as the app was only reachable on a private network. Now that others may host it on a public address, a copy of the database or of a backup must not be enough to log in with. So the keys are encrypted with a secret from the server's settings, `SONGELIER_SECRET_KEY`. It is kept with the server's setup, apart from the data and the backups. The app doesn't make a secret for itself: in the data folder it would be copied along with the database, and it would be lost when only the backups are left.

Without the secret phone apps are off and everything else works, rather than falling back to readable keys. With another secret the existing keys stop working, and each Member makes new ones. Someone who has the database and the settings can still read the keys.

The alternatives were a native iPhone app of our own, which is far more than the household wants to build and maintain, accepting only `apiKey`, which no App Store app can send today, and accepting the Member's own password, which would mean storing every password so it can be recovered, or sending it in every request.
