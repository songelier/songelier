# The app sends email, only for links into an account

Songelier sends email to its Members: a reset link to one who forgot their password, and an invite link to a new one. Until now cover search was the only thing that reached outside (ADR-0006). Without email, a Member who forgets their password has to get hold of an Admin, and an Admin has to pass every link on by hand.

Mail goes through an SMTP server that whoever runs the instance sets up. It is optional: without one, the app works as before, and Admins pass links on themselves. That keeps Songelier from depending on any mail company, and each household's instance uses a mail account of its own (ADR-0008).

Email is only for getting into an account, and is sent only when a Member or an Admin asks for a link. It holds the Member's username and the link, and nothing about their music. The app sends no news, reminders or statistics.

A reset link is only sent to an address its Member has confirmed, with a link that works only while they are logged in: a typing mistake would otherwise send a way into an account to a stranger, who could confirm it too. Invite links go to any address, as the account behind them is still empty.

The price is that whoever can read a Member's mail can get into their account, and that the mail provider sees who uses the instance. Links therefore expire, work once, and are never stored readable. An Admin who logs a Member out everywhere, for a stolen account, also makes their address unconfirmed, so that no link reaches a thief who has the mailbox.
