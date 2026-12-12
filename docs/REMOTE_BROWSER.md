# Server Browser Prototype

The optional browser profile runs a headed Chromium session on the server. The workbench embeds its noVNC view at `/browser/`; the browser and WebDriver ports are not published on the host. Selenium's VNC password prompt protects interactive control.

## Start

From the repository directory, set a strong one-time password in the current shell and start the browser overlay:

```bash
printf "noVNC password: "
IFS= read -r -s SOA_BROWSER_VNC_PASSWORD
printf "\n"
export SOA_BROWSER_VNC_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.browser.yml up -d --build
unset SOA_BROWSER_VNC_PASSWORD
```

Open the workbench at `http://127.0.0.1:8787`, select **服务器浏览器**, and click **启动浏览器**. Enter the noVNC password in the embedded viewer. The first session creates a Chromium profile for the active workspace. **结束会话** closes Chromium but keeps that profile for the next session.

The image is pinned to Selenium `4.54.0-20261124`. First build may take several minutes and the container is configured with 2 GB shared memory.

## Stop and remove

```bash
printf "noVNC password: "
IFS= read -r -s SOA_BROWSER_VNC_PASSWORD
printf "\n"
export SOA_BROWSER_VNC_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.browser.yml down
unset SOA_BROWSER_VNC_PASSWORD
```

The named `browser-profiles` volume is retained by `down`. To remove browser login state as well, explicitly remove that volume:

```bash
docker volume rm social-ops-agent_browser-profiles
```

The Compose project name can change the volume prefix; inspect `docker volume ls` if needed.
Deleting a workspace does not yet garbage-collect its directory inside this volume. Removing the volume clears every saved browser profile.

## Network and security

- The browser viewer is proxied through the workbench gateway so the iframe and WebSocket use the same origin.
- Do not publish Selenium ports `4444` or `7900` directly. Keep the existing workbench behind a trusted VPN or an authenticated HTTPS reverse proxy; the workbench itself does not provide user login.
- Use a unique alphanumeric VNC password. It is required by the browser container and is not stored in the workspace config. The Selenium VNC prompt is an extra session gate, not an internet-facing account system.
- This is a single-user, one-session prototype. The browser profile is selected by the active workspace slug, but simultaneous users and concurrent sessions are not supported.
- Demo mode disables browser session start/stop. The browser service is optional and is not started by the regular Compose command.
- The first version supports manual browsing and login only. It does not automate posting or expose WebDriver/MCP to the public network.
