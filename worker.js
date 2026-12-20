function hexToBytes(hex) {
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < hex.length; i += 2) {
    bytes[i / 2] = parseInt(hex.slice(i, i + 2), 16);
  }
  return bytes;
}

async function verifyDiscordSignature(request, rawBody, publicKeyHex) {
  const sig = request.headers.get("X-Signature-Ed25519");
  const timestamp = request.headers.get("X-Signature-Timestamp");
  if (!sig || !timestamp || !publicKeyHex) return false;

  const key = await crypto.subtle.importKey(
    "raw",
    hexToBytes(publicKeyHex),
    { name: "Ed25519" },
    false,
    ["verify"]
  );
  const message = new TextEncoder().encode(timestamp + rawBody);
  return crypto.subtle.verify("Ed25519", key, hexToBytes(sig), message);
}

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function ephemeral(content) {
  return jsonResponse({
    type: 4, // CHANNEL_MESSAGE_WITH_SOURCE
    data: { content, flags: 64 }, // 64 = Ephemeral (only visible to clicker)
  });
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("OK");

    const rawBody = await request.text();
    const isValid = await verifyDiscordSignature(request, rawBody, env.DISCORD_PUBLIC_KEY);
    if (!isValid) return new Response("Invalid signature", { status: 401 });

    const interaction = JSON.parse(rawBody);

    // 1. Discord Endpoint PING
    if (interaction.type === 1) {
      return jsonResponse({ type: 1 });
    }

    // 2. Slash Commands (/set_roi, /show_roi)
    if (interaction.type === 2) {
      const name = interaction.data.name;
      const opts = Object.fromEntries(
        (interaction.data.options || []).map((o) => [o.name, o.value])
      );

      if (name === "show_roi") {
        const { results } = await env.DB.prepare(
          "SELECT scope, min_roi_pct, min_profit, match_mode FROM roi_config ORDER BY scope"
        ).all();
        const lines = results.map(
          (r) =>
            `**${r.scope}**: \`${Math.round(r.min_roi_pct * 100)}%\` ROI | \`$${r.min_profit}\` min profit (${r.match_mode})`
        );
        return jsonResponse({
          type: 4,
          data: { content: "### Active ROI Thresholds\n" + lines.join("\n") },
        });
      }

      if (name === "set_roi") {
        const scope = (opts.category || "default").toLowerCase();
        const existing = await env.DB.prepare(
          "SELECT * FROM roi_config WHERE scope = ?"
        )
          .bind(scope)
          .first();

        const minRoi = opts.min_percent !== undefined ? opts.min_percent / 100 : existing?.min_roi_pct ?? 0.3;
        const minProfit = opts.min_profit !== undefined ? opts.min_profit : existing?.min_profit ?? 35.0;
        const mode = opts.mode || existing?.match_mode || "both";

        await env.DB.prepare(
          `INSERT INTO roi_config (scope, min_roi_pct, min_profit, match_mode, updated_at)
           VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
           ON CONFLICT(scope) DO UPDATE SET
             min_roi_pct = excluded.min_roi_pct,
             min_profit = excluded.min_profit,
             match_mode = excluded.match_mode,
             updated_at = CURRENT_TIMESTAMP`
        )
          .bind(scope, minRoi, minProfit, mode)
          .run();

        return jsonResponse({
          type: 4,
          data: {
            content: `Updated **${scope}** ROI rules → **${Math.round(minRoi * 100)}%** min ROI | **$${minProfit}** min profit (\`${mode}\`).`,
          },
        });
      }
    }

    // 3. Button Clicks (Claim Wave 1 / Claim Wave 2)
    if (interaction.type === 3) {
      const customId = interaction.data.custom_id || "";
      if (customId.startsWith("claim_w")) {
        const [, wavePart, listingId] = customId.split(":");
        const wave = wavePart === "claim_w1" || wavePart === "w1" ? 1 : 2;
        const user = interaction.member?.user || interaction.user;

        const existing = await env.DB.prepare(
          "SELECT username FROM wave_claims WHERE listing_id = ? AND wave = ?"
        )
          .bind(listingId, wave)
          .first();

        if (existing) {
          return ephemeral(`Wave ${wave} was already claimed by **${existing.username}**.`);
        }

        const listing = await env.DB.prepare(
          "SELECT title, url, wave1_offer, wave2_offer FROM listings WHERE id = ?"
        )
          .bind(listingId)
          .first();

        await env.DB.prepare(
          "INSERT INTO wave_claims (listing_id, wave, user_id, username) VALUES (?, ?, ?, ?)"
        )
          .bind(listingId, wave, user.id, user.username)
          .run();

        const offer = wave === 1 ? listing?.wave1_offer : listing?.wave2_offer;
        const offerText = offer ? `$${Math.round(offer)}` : "your target price";
        const opener =
          wave === 1
            ? `Hey! Is this still available? I know it's below asking, but I've got ${offerText} cash if you want it gone today.`
            : `Hi, I saw this is still up—would you take ${offerText} cash and I can swing by to pick it up?`;

        return ephemeral(
          `✅ You claimed **Wave ${wave}** for **${listing?.title || listingId}**.\n` +
            `**Link:** ${listing?.url || "N/A"}\n` +
            `**Suggested opener:**\n> ${opener}`
        );
      }
    }

    return ephemeral("Unhandled interaction.");
  },
};
