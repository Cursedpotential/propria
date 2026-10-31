#!/bin/bash

# Platform API container entrypoint: run the given command. No banner, no database wait:
# a missing dependency is reported by the route that needs it, never by a hung start.

exec "$@"
