# The clean machine the Phase 2 gate names: Python and git, and nothing of this
# lab's toolchain, home directory, keybase, or build cache.
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
ENV TZ=UTC LANG=C.UTF-8
WORKDIR /work
CMD ["/bin/sh"]
