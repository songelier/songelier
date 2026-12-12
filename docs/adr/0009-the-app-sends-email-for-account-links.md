# The app sends email, only for getting into an account

Songelier sends email to its Members: a reset link to one who forgot their password, an invite link to a new one, and a code when they log in. Until now cover search was the only thing that reached outside (ADR-0006). Without email, a Member who forgets their password has to get hold of an Admin, an Admin has to pass every link on by hand, and a guessed or leaked password is enough to get in.

Mail goes through an SMTP server that whoever runs the instance sets up. It is optional: without one, the app works as before, and Admins pass links on themselves. That keeps Songelier from depending on any mail company, and each household's instance uses a mail account of its own (ADR-0008).

Email is only for getting into an account, and is sent only when a Member or an Admin asks for a link, logs in or saves an address. It holds the Member's username and the link or code, and nothing about their music. The app sends no news, reminders or statistics.

## A mail server makes codes and addresses required

With a mail server, logging in takes the password and then a code mailed to the Member, and so every Member needs an email address. There is no separate setting: an instance that can send codes asks for them, for everyone.

We considered passkeys, which are stronger, as they can't be passed on to a fake site. But they ask more of people and their devices than everyone in a household can manage, and a Member who loses theirs needs a way back that is as weak as email. Codes need nothing that a Member doesn't have already.

A Member who saves a new address types in a code mailed to it, and keeps the old address until then: a typing mistake would otherwise lock them out, and send ways into their account to a stranger. A link wouldn't do for this, as it may be opened on a device where they can't log in yet. An address that an Admin gave is confirmed when its Member logs in with a code, or joins with a link, that was mailed there. Reset links only go to confirmed addresses; invite links go to any, as the account behind them is still empty.

Invite and reset links log in without a code. So an Admin, or the command line, can let someone in while mail doesn't work. A Member without an address can't add one when logging in, or a leaked password would be enough to do it: they ask an Admin.

## The price

- Whoever can read a Member's mail can get into their account, as both reset links and codes go there. Codes help against a guessed or leaked password, not against a lost mailbox.
- Nobody can log in with a password while mail doesn't work. Those already logged in stay so.
- The mail provider sees who uses the instance.

Links and codes therefore expire, work once, and are never stored readable. A code also works only in the browser that asked for it, for a few tries. An Admin who logs a Member out everywhere, for a stolen account, also makes their address unconfirmed, so that no link reaches a thief who has the mailbox.
