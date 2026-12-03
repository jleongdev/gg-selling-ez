// Stubbed auth calls — always succeed so the UI flow can be built and
// demoed before the backend wiring lands. Day 2 replaces these with real
// calls via lib/api.ts:
//   signIn -> POST /auth/login { email, password }
//   signUp -> POST /auth/register { email, password }
// (CSRF header, cookies, and Turnstile are handled inside lib/api.ts then.)

export interface AuthResult {
  ok: boolean;
}

export async function signIn(
  _email: string,
  _password: string,
): Promise<AuthResult> {
  await new Promise((resolve) => setTimeout(resolve, 300));
  return { ok: true };
}

export async function signUp(
  _email: string,
  _password: string,
): Promise<AuthResult> {
  await new Promise((resolve) => setTimeout(resolve, 300));
  return { ok: true };
}
