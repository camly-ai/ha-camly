"""Constants of the Camly integration."""

DOMAIN = "camly"
DEFAULT_BASE_URL = "https://api.camly.ai"

CONF_BASE_URL = "base_url"

# A watch (a config subentry): a camera, a question, and how often to ask.
SUBENTRY_WATCH = "watch"
CONF_CAMERA = "camera"
CONF_KIND = "kind"
CONF_QUESTION = "question"
CONF_INTERVAL = "interval"          # minutes
CONF_THRESHOLD = "threshold"
CONF_ONLY_WHEN = "only_when"        # an entity: the watch asks only while it is on / home / open

KIND_ASK = "ask"                    # yes or no
KIND_COUNT = "count"                # a number
KIND_READ = "read"                  # a text
KINDS = [KIND_ASK, KIND_COUNT, KIND_READ]

DEFAULT_INTERVAL = 5
MIN_INTERVAL = 1
MAX_INTERVAL = 1440
DEFAULT_THRESHOLD = 0.7
PRICE_PER_CHECK_EUR = 0.005         # shown in the watch form, so the monthly cost is no surprise

EVENT_ANSWER = "camly_answer"

SERVICE_ASK = "ask"
SERVICE_COUNT = "count"
SERVICE_READ = "read"
SERVICE_FIND = "find"
