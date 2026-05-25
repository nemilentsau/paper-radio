import { jsonError, runPaperRadioJson } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; agent?: "codex" | "claude"; dry_run?: boolean };
    const args = ["run-episode", "--episode-path", body.episode_path ?? "", "--agent", body.agent ?? "codex"];
    if (body.dry_run) args.push("--dry-run");
    return Response.json(await runPaperRadioJson(args, { invalidateIndex: true, defaultValue: { ok: true } }));
  } catch (error) {
    return jsonError(error);
  }
}
