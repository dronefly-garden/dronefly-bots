#!/bin/bash
# CuckooBee: the instance that permanently lacks the privileged intents. Prefix `c.`
exec "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/run_dev_bot" CuckooBee
