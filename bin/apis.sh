#!/bin/bash
# Apis: the small release-check instance (has both privileged intents). Prefix `a.`
exec "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/run_dev_bot" Apis
