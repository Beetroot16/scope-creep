// Google sign-in. The game server says which Supabase project to use.
import { AuthClient } from "@supabase/auth-js";

let project = null, client = null;

/** Start using a project. Also finishes a sign-in when Google has just sent the browser back. */
export function connect(signin) {
  project = signin;
  client = new AuthClient({ url: signin.url + "/auth/v1", headers: { apikey: signin.key }, storageKey: "scope-creep-signin",
                            flowType: "pkce", detectSessionInUrl: true, persistSession: true, autoRefreshToken: true });
}

/** Who is signed in: null, or their email and their name on the team's list (null if they are not on it). */
export async function whoAmI() {
  const { data: { session } } = await client.getSession();
  if (!session) return null;
  const email = session.user.email;
  const response = await fetch(`${project.url}/rest/v1/testers?select=name&email=eq.${encodeURIComponent(email.toLowerCase())}`,
    { headers: { apikey: project.key, Authorization: "Bearer " + session.access_token } });
  if (!response.ok) throw new Error("The testers list answered " + response.status);
  return { email, name: (await response.json())[0]?.name ?? null };
}

/** Why the sign-in that Google just sent back did not become a session, in the library's words. Null when nothing went wrong. */
export async function problem() {
  const { error } = await client.initialize();
  return error?.message ?? null;
}

export async function signIn() {
  const { error } = await client.signInWithOAuth({ provider: "google", options: { redirectTo: window.location.origin + "/", queryParams: { prompt: "select_account" } } });
  if (error) throw error;
}

export const signOut = () => client.signOut({ scope: "local" });

/** Proof of who is calling, with enough time left to last the whole call. Null when no sign-in is needed. */
export async function token() {
  if (!client) return null;
  let { data: { session } } = await client.getSession();
  if (session && session.expires_at - Date.now() / 1000 < 900) ({ data: { session } } = await client.refreshSession());
  return session?.access_token ?? null;
}
