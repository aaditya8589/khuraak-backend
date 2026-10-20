# Sign-in setup (Google + email code)

One-time setup so the Android app can sign users in and sync to Supabase.
Supabase project: `qnxmiwmwaeezryjlegcw` · Android app ID: `com.khuraak.app`

## 1. Run the database migration
Supabase → **SQL Editor** → New query → paste `db/002_auth_sync.sql` → **Run**.
Expect "Success. No rows returned". This turns on row-level security, so each user
can only read and write their own rows.

## 2. Get your debug SHA-1
In Android Studio's terminal (in the `android` folder):
```
.\gradlew signingReport
```
Under `Variant: debug`, copy the `SHA1:` value (like `AB:CD:...`).

## 3. Google Cloud: consent screen and two OAuth clients
At console.cloud.google.com:
1. Create a project named **Khuraak**.
2. **Google Auth Platform → Get started** (older consoles: APIs & Services → OAuth consent screen):
   app name **Khuraak**, your email as support and contact, audience **External**. Create.
3. **Audience → Test users → Add users**: add your own Gmail. While the app is in
   *Testing*, only listed test users can sign in.
4. **Clients → Create client → Web application**, name `Khuraak Supabase`.
   Authorized redirect URI: `https://qnxmiwmwaeezryjlegcw.supabase.co/auth/v1/callback`.
   Create, then copy the **Client ID** and **Client secret**.
5. **Clients → Create client → Android**, package name `com.khuraak.app`,
   SHA-1 from step 2. Create. (No value to copy; Google just needs it to exist.)

## 4. Supabase: enable Google
Supabase → **Authentication → Sign In / Providers → Google** → enable.
- **Client IDs**: the *Web* client ID from step 3.4
- **Client Secret**: the secret from step 3.4
- Leave **Skip nonce check** off. Save.

## 5. Supabase: email codes
Supabase → **Authentication → Emails → Templates → Magic Link**. Replace the body with:
```
<h2>Your Khuraak sign-in code</h2>
<p>Enter this code in the app: <strong>{{ .Token }}</strong></p>
<p>It expires in 1 hour. If you didn't ask for it, ignore this email.</p>
```
Supabase's built-in email sender only sends a few emails per hour, which is fine for
testing. Before launch, add your own SMTP provider under Authentication → Emails → SMTP.

## 6. App config
Edit `app/src/main/java/com/example/khuraak/data/SupabaseConfig.kt`:
- `PUBLISHABLE_KEY`: Supabase → Project Settings → API Keys → **Publishable key** (`sb_publishable_…`)
- `GOOGLE_WEB_CLIENT_ID`: the *Web* client ID from step 3.4

Both are safe inside the app. Never put the Supabase **secret / service_role** key or the
Google **client secret** in the app or in git.

## Later, before Play Store release
- Add the **release** keystore's SHA-1 (and Play App Signing's SHA-1) as more Android clients.
- Publish the consent screen (Audience → Publish app) so anyone can sign in.
- Phone OTP needs an SMS provider plus DLT registration in India.
