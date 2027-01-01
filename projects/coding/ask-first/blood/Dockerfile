# Blood and Rust side by side, with no access to your files. Build once, then run with --network none.
FROM rust:1-bookworm
ARG BLOOD=0.0.30
ARG SHA256=634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab
RUN apt-get update -qq && apt-get install -y -qq python3 clang-19 lld-19 >/dev/null
RUN curl -fsSL -o /tmp/b.tgz https://github.com/anomalyco/blood/releases/download/v$BLOOD/blood-$BLOOD-linux-x86_64.tar.gz \
 && echo "$SHA256  /tmp/b.tgz" | sha256sum -c - && mkdir /opt/blood && tar xzf /tmp/b.tgz -C /opt/blood \
 && ln -s "$(find /opt/blood -name blood -type f -perm -u+x | head -1)" /usr/local/bin/blood
RUN useradd -m u
USER u
WORKDIR /home/u
COPY bench.py try.sh ./
