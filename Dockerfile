# A clean, pinned environment for re-deriving the site's baked numbers.
# Nothing from the host's node_modules is used; the recalc is Python + the lab logs.
FROM node:24-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
ENV HOME=/lab
CMD ["sh", "/lab/site/scripts/recalc.sh"]
