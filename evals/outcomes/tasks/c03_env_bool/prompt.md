Bug report from ops:

> We set DEBUG=false in the environment and the app still runs in debug mode. Same with DEBUG=0.

get_bool in config.py just calls bool() on the string. It should read the variable case-insensitively and ignoring surrounding whitespace: true/1/yes/on mean True, false/0/no/off mean False. An unset or empty variable returns the default, and any other value raises ValueError.
