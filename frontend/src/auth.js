// Google sign-in. The game server says which Supabase project to use.

let project = null, client = null;

/** Start using a project. Also finishes a sign-in when Google has just sent the browser back. */
export async function connect(signin) {
  const { AuthClient } = await import("@supabase/auth-js");
  if (client && project.url === signin.url) return;
  project = signin;
  client = new AuthClient({ url: signin.url + "/auth/v1", headers: { apikey: signin.key }, storageKey: "scope-creep-signin",
                            flowType: "pkce", detectSessionInUrl: true, persistSession: true, autoRefreshToken: true });
}

/** Ask the database something as the signed-in player (supabase/migrations says what each question returns). */
async function ask(question, values = {}, signal) {
  const { data: { session } } = await client.getSession();
  if (!session) throw new Error("Sign in first.");
  const response = await fetch(`${project.url}/rest/v1/rpc/${question}`, { method: "POST", body: JSON.stringify(values), signal,
    headers: { apikey: project.key, Authorization: "Bearer " + session.access_token, "Content-Type": "application/json" } });
  if (!response.ok) throw new Error("The database answered " + response.status);
  return response.json();
}

/** Who is signed in: null, or { id, name, admin, tokens }. tokens is null for an admin, who has no limit. */
export async function whoAmI() {
  const { data: { session } } = await client.getSession();
  return session ? ask("my_account") : null;
}

/** The player's own calls, newest first. */
export const myCalls = () => ask("my_history");
export const recentSkills = () => ask("my_recent_skills");

/** The global leaderboard, best first: [{ place, name, points, won, played, team, me }]. */
export const leaderboard = () => ask("leaderboard");

/** Everything the game showed them about one call, or null if it was not kept. */
export const myCall = (id, signal) => ask("my_call", { call_id: id }, signal);

/** The recording of one of their calls, as an address an audio player can use. */
export async function myRecording(me, id) {
  const { data: { session } } = await client.getSession();
  const response = await fetch(`${project.url}/storage/v1/object/authenticated/calls/${me.id}/${id}.ogg`,
    { headers: { apikey: project.key, Authorization: "Bearer " + session?.access_token } });
  if (!response.ok) throw new Error("There is no recording of this call.");
  return URL.createObjectURL(await response.blob());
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

/** Proof of who is calling, with enough time left to last the whole call. Null when sign-in is unavailable. */
export async function token() {
  if (!client) return null;
  let { data: { session } } = await client.getSession();
  if (session && session.expires_at - Date.now() / 1000 < 900) ({ data: { session } } = await client.refreshSession());
  return session?.access_token ?? null;
}

/** Observe sign-out and account changes in this or another tab. Never await a DB call inside the auth callback. */
export function watchIdentity(onChange) {
  let id;
  const { data: { subscription } } = client.onAuthStateChange((event, session) => {
    const next = session?.user?.id || null;
    if (next === id) return;
    id = next;
    onChange(next);
  });
  return () => subscription.unsubscribe();
}

export const campaign = () => ask("my_campaign");
