# One isolated instance per household

An instance of Songelier serves one household. Whoever hosts it for more than one runs a separate instance for each: its own Docker container, network, database, secrets and storage, with nothing shared but the image. Music is never shared between instances.

The alternative was several households in one instance, each with a Collection of its own. Every query would then have to keep them apart, and one forgotten condition would show a household's music to another. Sharing music outside the household is a legal grey zone at best, so that must not be possible by accident, let alone as a feature. With separate containers the app stays as simple as it is: one Collection, and Members who trust each other with it, so that any Member may edit its tags.

Isolation limits what a break-in reaches; it doesn't prevent one. Containers on a server share its kernel, and each instance faces the internet alone. So the app checks logins before reading uploads, limits what a request or a conversion may cost, and runs as an ordinary user in a container that can write to its own volumes and nothing else.

The price is more to run: every instance is updated and backed up by itself, and takes its own share of memory.
