# ---------------------------------------------------------------------------
# config.py: settings the scrapers need.
# ---------------------------------------------------------------------------
# Each setting is read from an "environment variable" first (a named value the computer
# hands to the program when it starts). On GitHub, those come from the repo's Secrets, so
# your email and keys never get saved inside the repo. On your Mac you can either set the
# same environment variables or just type the values between the quotes below
# (fine on your own computer, but then don't push this file to GitHub).
import os

# The SEC (and a few other sites) ask every automated tool to say who it is, with an email
# they can contact if your script misbehaves. If you leave this blank, the SEC will often
# block you with a "403 Forbidden" error. Example: "Jane Doe jane@example.com"
# GitHub Secret name: ALTDATA_CONTACT
CONTACT = os.environ.get("ALTDATA_CONTACT", "")

# Where one-off CSV files get saved by common.save().
OUTPUT_FOLDER = "outputs"

# OPTIONAL: Reddit blocks anonymous scripts. To use reddit.search(), make a free "script" app
# at https://www.reddit.com/prefs/apps (log in, click "create another app", pick "script",
# put http://localhost:8080 as the redirect uri). client id = the short code under the app
# name, secret = the "secret" field. GitHub Secret names: REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET.
# (The weekly watcher uses Arctic Shift for Reddit, which needs no key.)
REDDIT_CLIENT_ID = os.environ.get("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.environ.get("REDDIT_CLIENT_SECRET", "")
