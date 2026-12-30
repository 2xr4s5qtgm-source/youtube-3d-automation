import sys
from google_auth_oauthlib.flow import InstalledAppFlow

if len(sys.argv) != 2:
    print("Usage: python auth_youtube.py client_secret.json")
    raise SystemExit(2)

flow = InstalledAppFlow.from_client_secrets_file(
    sys.argv[1], scopes=["https://www.googleapis.com/auth/youtube.upload"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nSAVE THESE AS PRIVATE GITHUB ACTIONS SECRETS")
print("YOUTUBE_CLIENT_ID =", creds.client_id)
print("YOUTUBE_CLIENT_SECRET =", creds.client_secret)
print("YOUTUBE_REFRESH_TOKEN =", creds.refresh_token)
