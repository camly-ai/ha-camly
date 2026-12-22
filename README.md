# Camly for Home Assistant

[![Validate](https://github.com/camly-ai/ha-camly/actions/workflows/validate.yml/badge.svg)](https://github.com/camly-ai/ha-camly/actions/workflows/validate.yml)

Ask any Home Assistant camera a question in plain words, and use the answer in your automations.

- "Is there a parcel on the doormat?" → `true`, with a one-line description
- "How many cars are in the driveway?" → `2`
- "The number plate of the car at the gate" → `AB-123-CD`
- "Is the garage door open?" every 5 minutes → a binary sensor you can put on a dashboard

No model to download, no GPU, no training. Each answer is one call to the [Camly API](https://platform.camly.ai/docs), which looks at the picture and answers.

## What you need

- Home Assistant 2025.8 or newer, with at least one camera entity (any integration: ONVIF, RTSP, Frigate, UniFi, Reolink, ESPHome, a generic camera…).
- A Camly API key. The account is free at [platform.camly.ai](https://platform.camly.ai/?utm_source=github&utm_medium=readme&utm_campaign=ha-camly): it starts with €5 of credit (about 1,000 checks), then 100 free checks every month, no card needed. A **test key** costs nothing and gives made-up answers, which is enough to build your automations before going live.

## Install

With [HACS](https://hacs.xyz):

1. HACS → the three dots → **Custom repositories** → add `https://github.com/camly-ai/ha-camly` as an **Integration**.
2. Search for **Camly**, download it, and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Camly**, and paste your API key.

By hand: copy `custom_components/camly` into the `custom_components` folder of your configuration, restart, then add the integration.

## Actions

Each action takes a camera (`entity_id`) and answers in `response_variable`.

| Action | You give | You get |
|---|---|---|
| `camly.ask` | `question` (yes or no) | `answer` (true or false), `confidence`, `description` |
| `camly.count` | `question`, optional `unit` | `value` |
| `camly.read` | `question` (which text) | `text` |
| `camly.find` | `item`, optional `count` | `found`, `seen`, `wanted` |

### Tell me when a parcel is left at the door

```yaml
automation:
  - alias: Parcel at the door
    triggers:
      - trigger: state
        entity_id: binary_sensor.front_door_motion
        to: "off"
        for: "00:00:20"
    actions:
      - action: camly.ask
        data:
          entity_id: camera.front_door
          question: Is there a parcel or a package on the doormat?
        response_variable: parcel
      - if: "{{ parcel.answer }}"
        then:
          - action: notify.mobile_app_phone
            data:
              title: Parcel delivered
              message: "{{ parcel.description }}"
```

The camera's own motion sensor decides *when* to look, so you pay for one check per visit, not for a stream.

### Did I leave the garage open?

```yaml
automation:
  - alias: Garage open at night
    triggers:
      - trigger: time
        at: "22:30:00"
    actions:
      - action: camly.ask
        data:
          entity_id: camera.garage
          question: Is the garage door open?
        response_variable: garage
      - if: "{{ garage.answer }}"
        then:
          - action: notify.mobile_app_phone
            data:
              message: "The garage is still open. {{ garage.description }}"
```

### With Frigate

Frigate tells you *that* a person or a car was there. Camly answers the next question: what did they do? Let Frigate's event decide when to look, and ask one question when the event ends.

```yaml
automation:
  - alias: Did the visitor leave a parcel?
    triggers:
      - trigger: mqtt
        topic: frigate/events
    conditions:
      - condition: template
        value_template: >
          {{ trigger.payload_json.type == 'end'
             and trigger.payload_json.after.camera == 'front_door'
             and trigger.payload_json.after.label == 'person' }}
    actions:
      - action: camly.ask
        data:
          entity_id: camera.front_door
          question: Is there a parcel or a package on the doormat?
        response_variable: parcel
      - if: "{{ parcel.answer }}"
        then:
          - action: notify.mobile_app_phone
            data:
              title: Parcel delivered
              message: "{{ parcel.description }}"
```

Frigate filters the motion for free on your own machine, so Camly is asked only once per real visit. The same pattern works for "Is the gate still open?" after a car event, or "Is a bin at the kerb?" on collection day.

### Other ideas

- `camly.count`: cars in the driveway, people in the queue at your shop, bins at the kerb.
- `camly.read`: a water or gas meter, the display of an old boiler, a number plate.
- `camly.find`: "a bicycle" in the shed before you lock up.
- `camly.ask` on a snapshot file: pass `image_file: /config/www/snapshot.jpg` instead of a camera.

Every answer also fires a `camly_answer` event, if you prefer to trigger on that.

## Watches

A watch asks one camera one question on a schedule and shows the answer as an entity. Add one from the integration's page with **Add a watch**:

- **Yes or no** → a binary sensor (on when the answer is yes)
- **A number** → a sensor with the value
- **A text** → a sensor with the text

Each entity carries the `description`, the `confidence` and when it was last checked.

**Only while this is on** keeps the cost down: point it at a motion sensor, a schedule or a person, and the watch asks only while that entity is on, home or open.

## What it costs

One answer is one check: €0.005. A parcel automation that fires ten times a day costs about €1.50 a month. A watch every 5 minutes around the clock is 288 checks a day, about €1.45 a day, so ask as often as the scene can really change, and use **Only while this is on**. Set a monthly budget on your key in the Camly console and nothing can run past it.

## Privacy

The picture is sent to Camly over HTTPS for the check and is not kept. Camly does not identify people, recognise faces or infer emotions; questions that ask for this are refused.

## Troubleshooting

- **"Camly does not accept this key"**: copy the key again from the console; a revoked key cannot be used.
- **The answer never changes**: you are using a test key. Test keys give the same made-up answer for the same picture. Switch to a live key.
- **402 insufficient balance**: the credit is used up. Top up in the console, or wait for next month's free checks.
- **No picture from the camera**: open the camera entity in Home Assistant and check that it shows a picture.

Questions and ideas: [open an issue](https://github.com/camly-ai/ha-camly/issues).
