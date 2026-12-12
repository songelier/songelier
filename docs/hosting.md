# Hosting Songelier

What to know when you run an instance, beyond starting the image.

## Logs

Phone apps send their login in the address of every request under `/rest`: the API key itself, or a token that works just as well. Songelier leaves these out of its own log. A reverse proxy in front of it sees the same addresses, so **turn its access log off for `/rest`, or make it leave out the query** (everything after the `?`). The same goes for anything else that records addresses, such as a monitoring service.

## HTTPS

Serve the app over HTTPS, at an address of its own (not under a path). The login cookie only works over HTTPS, except on `localhost`. The reverse proxy must pass on the `Host` header unchanged: the app compares it with where a request says it comes from, to keep other sites from acting for a Member.

The app sends its own security headers, a Content-Security-Policy among them. Don't let the proxy replace them.
