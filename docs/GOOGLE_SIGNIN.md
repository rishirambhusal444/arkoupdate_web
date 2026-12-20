# Google sign-in for the web reader

1. In [Google Auth Platform](https://console.cloud.google.com/auth/clients), choose the project, complete branding and audience setup, and add test users if Google requires them.
2. Create a **Web application** client. Under **Authorized JavaScript origins**, add both `http://localhost` and `http://localhost:8031`. Use only an origin without a path, hash or trailing slash. The popup flow uses no redirect URI.
3. Run `Setup-Arko-Google.cmd` from the project directory and paste the public client ID ending in `.apps.googleusercontent.com`. Never enter a client secret. Alternatively set `ARKO_GOOGLE_CLIENT_ID` for the backend process.
4. Launch `Open-Arko-Reader.cmd`. Open [Profile](http://localhost:8031/#login) and choose **Continue with Google**. Reload the page if it was already open. The button is available only on the connected reader with a configured client. On 127.0.0.1:8031, the Google sign-in link opens the localhost profile before starting OAuth. Browser preferences saved under 127.0.0.1 are separate from localhost.
5. New readers choose a unique username. Existing accounts must confirm their Arko password on the first connection. Only verified Gmail accounts are accepted. The server uses Google’s subject ID for later sign-ins. Google authentication does not assign staff roles. The Super Admin approval workflow still applies.
6. Password sign-in and email verification remain independent. Google-only users can add a password through Change password once email delivery is configured. Use a different browser profile for a second account.

For a hosted deployment, configure the actual HTTPS origin and the matching Web client on the account server. The offline HTML and static preview have no authentication backend.

[Google client setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid) · [Google ID token verification](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)

