FROM ghcr.io/silnrsi/smith:latest

ENV LANG=C.UTF-8

USER root

WORKDIR /usr/local/src

# Install requirements
RUN apt-get update -qy
RUN apt-get install -qy --no-install-recommends fontforge
RUN pip3 install fontbakery

COPY ./source/* ./tests/* ./preflight ./run.sh ./wscript /smith/

CMD tail -f /dev/null
