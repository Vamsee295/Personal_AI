# Connect Outlook to Ultron (one-time, ~5 minutes, free)

Microsoft no longer allows app passwords for Outlook.com/Hotmail, so Ultron signs in with Microsoft's
own login page (OAuth "device code" flow). For that, Microsoft needs to know about the app, and you
register it once under your own account. Ultron only asks for **read** access to mail (`Mail.Read`).

## 1. Register the app

1. Go to <https://entra.microsoft.com> (or <https://portal.azure.com>) and sign in with the Microsoft account
   whose mail you want Ultron to read.
   *If it asks you to create a directory/tenant or a free Azure account first, the free option is fine.*
2. **Identity → Applications → App registrations → New registration**.
3. Fill in:
   - **Name:** `Ultron`
   - **Supported account types:** *Accounts in any organizational directory and personal Microsoft accounts*
   - **Redirect URI:** leave empty
4. Click **Register**, then copy the **Application (client) ID** (a GUID) from the Overview page.

## 2. Allow device sign-in

1. In the app, open **Authentication** (or **Authentication (Preview) → Settings**).
2. Set **Allow public client flows** to **Yes** and **Save**.

## 3. Permissions (usually already fine)

**API permissions** should list Microsoft Graph → `User.Read`. Ultron requests `Mail.Read` and
`offline_access` itself at sign-in, and you approve them on Microsoft's consent screen.
You don't need a client secret.

## 4. Give Ultron the ID

Add this line to `backend/.env`:

```
OUTLOOK_CLIENT_ID=<the Application (client) ID>
```

Restart Ultron, then open **Settings → Inboxes → Connect Outlook**. A code appears and Microsoft's sign-in page
opens. Enter the code, sign in and accept. Settings then shows your Outlook address.

## Notes

- The sign-in token is stored in `backend/memory/outlook_token.json`, which git ignores. It refreshes itself;
  **Disconnect** deletes it.
- Work or school (Microsoft 365) accounts may need their admin to allow the app.
- To revoke access at any time: <https://account.live.com/consent/Manage> (personal accounts).
