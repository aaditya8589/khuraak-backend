// Khuraak recipe AI: used only when the app's recipe library has nothing that fits a craving.
//
// The model may only pick ingredients from ingredients.json (IFCT 2017 / USDA values) and
// grams per serving; this function does the calorie maths itself, so numbers are never made up.
//
// AI provider (Supabase dashboard > Edge Functions > Secrets), first one set wins:
//   GROQ_API_KEY       free tier (console.groq.com), model GROQ_MODEL or openai/gpt-oss-120b
//   ANTHROPIC_API_KEY  paid, Claude Haiku
// SUPABASE_URL and SUPABASE_ANON_KEY are provided automatically.

import { createClient } from "jsr:@supabase/supabase-js@2";
import INGREDIENTS from "./ingredients.json" with { type: "json" };

const CLAUDE_MODEL = "claude-haiku-5-5";
const GROQ_MODEL = Deno.env.get("GROQ_MODEL") ?? "openai/gpt-oss-120b";
const DAILY_LIMIT = 15;
const TAGS = ["chatpata", "spicy", "tangy", "sweet", "chocolate", "crunchy", "creamy", "comfort", "refreshing",
  "savory", "breakfast", "lunch", "dinner", "snack", "dessert", "drink", "no_cook", "quick"];
const NONVEG = new Set(["chicken_breast", "chicken_curry_cut", "fish_rohu", "mutton"]);
const EGG = new Set(["egg_raw", "egg_boiled", "egg_white"]);
const NOT_JAIN = new Set(["onion", "garlic", "potato", "carrot", "ginger", "mooli", "arbi", "mushroom", ...NONVEG, ...EGG]);
const FATS = new Set(["oil", "ghee", "mustard_oil", "butter"]);

type Ing = { name: string; kcal: number; protein_g: number; carbs_g: number; fat_g: number; fibre_g: number };
const TABLE = INGREDIENTS as Record<string, Ing>;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function allowed(id: string, diet: string): boolean {
  if (diet === "veg") return !NONVEG.has(id) && !EGG.has(id);
  if (diet === "jain") return !NOT_JAIN.has(id);
  if (diet === "egg") return !NONVEG.has(id);
  return true;
}

function systemPrompt(diet: string, goal: string, kcalLeft: number | null, proteinLeft: number | null): string {
  const list = Object.entries(TABLE).filter(([id]) => allowed(id, diet)).map(([id, v]) => `${id}: ${v.name}`).join("\n");
  const budget = kcalLeft != null ? `The user has about ${kcalLeft} kcal left today` +
    (proteinLeft != null ? ` and needs ${proteinLeft} g more protein.` : ".") : "";
  const goalRule = goal === "bulk"
    ? "Goal: lean bulk. Aim for 450-700 kcal per serving with plenty of protein."
    : goal === "cut"
    ? "Goal: fat loss. Keep it under about 400 kcal per serving, protein-forward, light on oil and sugar."
    : "Goal: maintain weight. Balanced, about 300-550 kcal per serving.";
  return `You are Khuraak's recipe helper for Indian home cooks and hostel students.
Suggest 1 or 2 healthy, simple recipes that satisfy the user's craving.

Rules:
- Use ONLY ingredient ids from the list below. Grams are RAW per serving (dry dal, dry soya, uncooked rice).
- Diet "${diet}" is strict: veg = no meat, fish or egg; egg = no meat or fish; jain = veg and no onion, garlic, potato, carrot, ginger, radish or mushroom.
- ${goalRule} ${budget}
- At most 10 g of oil, ghee or butter per serving. Prefer home ingredients found in India.
- Spices, salt, herbs and sauces with negligible calories go in "extras" (no grams).
- Ingredients only, no cooking steps. "tip" is one short line at most.
- tags: choose from ${TAGS.join(", ")}.
- If the request is not about food, or asks for crash dieting, skipping meals, or anything unsafe, return no recipes and a short, kind message.

Reply with ONLY this JSON, nothing else:
{"message": "one friendly line", "recipes": [{"name": "...", "serving": "1 bowl", "ingredients": [{"id": "paneer", "grams": 80}], "extras": ["chaat masala"], "tags": ["spicy"], "tip": "..."}]}

Ingredient ids:
${list}`;
}

function parseModelJson(text: string): any {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("no json");
  return JSON.parse(text.slice(start, end + 1));
}

/** Validates the model's recipe and computes nutrition from the ingredient table. */
function finish(r: any, diet: string) {
  const items: { id: string; grams: number }[] = [];
  let fat = 0;
  for (const i of Array.isArray(r?.ingredients) ? r.ingredients : []) {
    const id = String(i?.id ?? "");
    const grams = Number(i?.grams);
    if (!(id in TABLE) || !allowed(id, diet) || !(grams > 0)) continue;
    let g = Math.min(grams, 400);
    if (FATS.has(id)) { g = Math.min(g, 10 - fat); fat += g; if (g <= 0) continue; }
    items.push({ id, grams: Math.round(g) });
  }
  if (items.length === 0) return null;
  const n = { kcal: 0, protein_g: 0, carbs_g: 0, fat_g: 0, fibre_g: 0 };
  for (const { id, grams } of items) {
    const v = TABLE[id];
    n.kcal += v.kcal * grams / 100; n.protein_g += v.protein_g * grams / 100; n.carbs_g += v.carbs_g * grams / 100;
    n.fat_g += v.fat_g * grams / 100; n.fibre_g += v.fibre_g * grams / 100;
  }
  const round = (x: number) => Math.round(x * 10) / 10;
  const ids = new Set(items.map((i) => i.id));
  return {
    id: "ai_" + crypto.randomUUID().slice(0, 8),
    name: String(r.name ?? "Recipe").slice(0, 60),
    serving: String(r.serving ?? "1 serving").slice(0, 30),
    ingredients: items.map((i) => ({ name: TABLE[i.id].name, grams: i.grams })),
    extras: (Array.isArray(r.extras) ? r.extras : []).slice(0, 8).map((e: unknown) => String(e).slice(0, 30)),
    tags: (Array.isArray(r.tags) ? r.tags : []).filter((t: unknown) => TAGS.includes(String(t))),
    tip: String(r.tip ?? "").slice(0, 120),
    diet: [...ids].some((i) => NONVEG.has(i)) ? "nonveg" : [...ids].some((i) => EGG.has(i)) ? "egg" : "veg",
    jain: ![...ids].some((i) => NOT_JAIN.has(i)),
    nutrition: { kcal: round(n.kcal), protein_g: round(n.protein_g), carbs_g: round(n.carbs_g), fat_g: round(n.fat_g), fibre_g: round(n.fibre_g) },
    source: "ai",
  };
}

/** Groq: OpenAI-style chat API, free tier. */
async function askGroq(key: string, system: string, user: string): Promise<string> {
  const res = await fetch("https://api.groq.com/openai/v1/chat/completions", {
    method: "POST",
    headers: { "Authorization": `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      model: GROQ_MODEL,
      messages: [{ role: "system", content: system }, { role: "user", content: user }],
      temperature: 0.7,
      max_completion_tokens: 2000,
    }),
  });
  if (!res.ok) throw new Error(`groq ${res.status}`);
  const out = await res.json();
  return String(out?.choices?.[0]?.message?.content ?? "");
}

/** Claude (paid). */
async function askClaude(key: string, system: string, user: string): Promise<string> {
  const res = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json" },
    body: JSON.stringify({ model: CLAUDE_MODEL, max_tokens: 900, system, messages: [{ role: "user", content: user }] }),
  });
  if (!res.ok) throw new Error(`claude ${res.status}`);
  const out = await res.json();
  return (out?.content ?? []).filter((c: any) => c.type === "text").map((c: any) => c.text).join("");
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return json({ error: "method" }, 405);
  const groqKey = Deno.env.get("GROQ_API_KEY");
  const claudeKey = Deno.env.get("ANTHROPIC_API_KEY");
  if (!groqKey && !claudeKey) return json({ error: "not_configured" }, 503);

  // Signed-in users only; the quota is counted per user.
  const supabase = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY")!, {
    global: { headers: { Authorization: req.headers.get("Authorization") ?? "" } },
  });
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return json({ error: "sign_in" }, 401);

  let body: any;
  try { body = await req.json(); } catch { return json({ error: "bad_request" }, 400); }
  const query = String(body?.query ?? "").trim().slice(0, 300);
  const diet = ["veg", "egg", "nonveg", "jain"].includes(body?.diet) ? body.diet : "veg";
  const goal = ["cut", "maintain", "bulk"].includes(body?.goal) ? body.goal : "maintain";
  const kcalLeft = Number.isFinite(body?.kcal_left) ? Math.round(body.kcal_left) : null;
  const proteinLeft = Number.isFinite(body?.protein_left) ? Math.round(body.protein_left) : null;
  if (!query) return json({ error: "bad_request" }, 400);

  const { data: ok, error: quotaError } = await supabase.rpc("use_ai_quota", { daily_limit: DAILY_LIMIT });
  if (quotaError) return json({ error: "quota_check" }, 500);
  if (!ok) return json({ error: "limit", limit: DAILY_LIMIT }, 429);

  const system = systemPrompt(diet, goal, kcalLeft, proteinLeft);
  const userMessage = `<request>${query}</request>`;
  let text: string;
  try {
    text = groqKey ? await askGroq(groqKey, system, userMessage) : await askClaude(claudeKey!, system, userMessage);
  } catch {
    return json({ error: "ai_unavailable" }, 502);
  }

  let parsed: any;
  try { parsed = parseModelJson(text); } catch { return json({ error: "ai_unavailable" }, 502); }
  const recipes = (Array.isArray(parsed?.recipes) ? parsed.recipes : []).slice(0, 2)
    .map((r: any) => finish(r, diet)).filter((r: any) => r !== null);
  return json({ message: String(parsed?.message ?? "").slice(0, 200), recipes });
});
