# Pinned official Selenium image with a persistent, seluser-owned profile root.
FROM selenium/standalone-chromium:4.54.0-20261124

USER root
RUN mkdir -p /home/seluser/browser-profiles && chown -R 1200:1201 /home/seluser/browser-profiles
USER 1200:1201
