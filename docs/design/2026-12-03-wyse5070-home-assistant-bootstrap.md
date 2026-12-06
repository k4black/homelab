# Home Assistant setup on Wyse5070

Wyse5070 runs Home Assistant Container and Matter.js Server. Home Assistant includes the Matter and HomeKit Bridge integrations. Matter uses a separate server process. [Compose image versions](../../files/wyse5070/docker-compose.yml.j2), [HomeKit Bridge](https://www.home-assistant.io/integrations/homekit/), [Matter integration](https://www.home-assistant.io/integrations/matter/).

## First boot and app setup

| Component | Ansible and Compose | Home Assistant or Apple app |
|---|---|---|
| Home Assistant | Start the container and seed its YAML files. Preserve its configuration directory on subsequent runs. | Create the owner account. For a fresh install, save and confirm the HTTP proxy settings in Home Assistant. [HTTP settings](https://www.home-assistant.io/integrations/http/). |
| Matter | Start Matter.js Server and preserve its data volume. Test the local WebSocket. The Home Assistant project supports its managed Matter app on Home Assistant OS. It documents the separate server option for Container. [Docker configuration](https://github.com/matter-js/matterjs-server/blob/v1.6.1/docs/docker.md), [Matter installation types](https://www.home-assistant.io/integrations/matter/#supported-installation-types). | Open **Settings → Devices & services → Add integration → Matter**. Enter `ws://127.0.0.1:5580/ws` in the server URL field. The integration checks the connection and server version before it saves the entry. [Matter config flow in 2026.11.3](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/matter/config_flow.py#L189-L238). |
| HomeKit Bridge | Seed a `homekit:` entry with an explicit list of entities if the owner chooses a managed bridge. The integration also supports setup from the UI. | Choose which entities Apple Home can control. After Home Assistant starts the bridge, scan its QR code or enter its PIN in Apple Home on the LAN. Use one configuration method for each bridge. [HomeKit Bridge setup and filters](https://www.home-assistant.io/integrations/homekit/). |
| OpenThread Border Router | Start the container after the Sonoff model, OpenThread RCP firmware, and serial path are known. Preserve its Thread dataset. | Add the **OpenThread Border Router** integration with `http://127.0.0.1:8081`. Choose the preferred Thread network and send its credentials to the iPhone from the Companion app. [OpenThread Border Router](https://www.home-assistant.io/integrations/otbr/), [Thread settings](https://www.home-assistant.io/integrations/thread/). |

## Matter on an existing Container installation

**Recommendation.** Keep Ansible responsible for Matter.js Server, its persistent volume, and its health check. Add **Matter** once in Home Assistant and submit `ws://127.0.0.1:5580/ws`. The two containers use host networking, so Home Assistant can reach the server through loopback. Home Assistant stores the integration entry in its persistent config directory. [Wyse5070 Compose template](../../files/wyse5070/docker-compose.yml.j2), [Matter.js Docker setup](https://github.com/matter-js/matterjs-server/blob/v1.6.1/docs/docker.md), [Matter config flow in 2026.11.3](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/matter/config_flow.py#L189-L219).

The installed Matter client on Wyse5070 connected to the server on December 3, 2026. Home Assistant had no Matter integration entry at the time.

- Operators on Reddit report success with a separate Matter server and the local WebSocket in Home Assistant. One thread describes the Python server. Its connection pattern also matches the current Matter.js documentation. [Docker Matter setup](https://www.reddit.com/r/homeassistant/comments/1vndb41/how_to_setup_matter_with_slzb_ultima/), [Docker commissioning notes](https://www.reddit.com/r/homeassistant/comments/1modbgd), [Matter.js Docker setup](https://github.com/matter-js/matterjs-server/blob/v1.6.1/docs/docker.md).
- Reddit automation discussions describe using Ansible for YAML and using the app or backups for integration entries. Home Assistant Container starts Matter's manual config flow. Its background installation path requires Supervisor. [Reddit configuration discussion](https://www.reddit.com/r/homeassistant/comments/100t5ro), [Home Assistant YAML policy](https://www.home-assistant.io/blog/2020/04/14/the-future-of-yaml/), [Matter config flow in 2026.11.3](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/matter/config_flow.py#L189-L238).

### Optional Ansible bootstrap

The tagged Core source shows this frontend flow. It requires a Home Assistant administrator bearer token. Use it as an opt-in task for repeated clean builds. Keep the token in BWS, use loopback on Wyse5070 or verified HTTPS, and set `no_log: true` on each task that uses it. [Core flow endpoints](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/config/config_entries.py#L157-L236), [REST authentication](https://developers.home-assistant.io/docs/api/rest/).

1. Use `ansible.builtin.uri` to call `GET /api/config/config_entries/entry?domain=matter`. Skip creation if a Matter entry exists. Inspect the state of an existing entry and preserve its configuration.
2. With no existing entry, send `{"handler":"matter"}` to `POST /api/config/config_entries/flow`. Require `type: form` and `step_id: manual`. Save the returned `flow_id`.
3. Send `{"url":"ws://127.0.0.1:5580/ws"}` to `POST /api/config/config_entries/flow/{flow_id}`. Require `type: create_entry`. A response can contain a form with errors and HTTP 200.
4. Repeat the entry lookup. Verify that the entry reaches `state: loaded`. Use the same entry check before every later run.

[Entry lookup](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/config/config_entries.py#L73-L90), [Matter URL schema and validation](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/matter/config_flow.py#L37-L53), [Entry state response](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/config_entries.py#L663-L689).

The API in step 1 returns the state and omits the configured WebSocket URL. Preserve existing entries because submitting a new Matter flow can change the URL and reload the integration. A successful integration setup does not commission devices. [Matter entry creation](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/matter/config_flow.py#L304-L332), [Matter commissioning](https://www.home-assistant.io/integrations/matter/#adding-a-matter-device-to-home-assistant).

### Device pairing
- To pair a new Matter device, turn on Bluetooth on the iPhone. Use the Home Assistant Companion app to scan the Matter QR code on the LAN. The phone handles Bluetooth for this flow. Host Bluetooth access is a separate option for devices that require it. [Matter commissioning](https://www.home-assistant.io/integrations/matter/#adding-a-matter-device-to-home-assistant), [Bluetooth requirements for Container](https://www.home-assistant.io/integrations/bluetooth/#additional-details-for-container).
- To use a Matter accessory in Apple Home as well, use **Share device** in Home Assistant. Use HomeKit Bridge for selected entities that you want to expose through Home Assistant. If Apple Home already controls a Matter accessory directly, exclude that accessory from the bridge to avoid duplicate controls. [Matter sharing](https://www.home-assistant.io/integrations/matter/#sharing-a-device-across-platforms), [HomeKit filters](https://www.home-assistant.io/integrations/homekit/#configure-filter).

Apple documents local Matter control without a home hub on iOS 18 or later. Check its separate iPhone and Thread conditions before you plan Apple Home pairing for a Thread device. [Apple Matter pairing](https://support.apple.com/en-us/102135#home-app).
