import { invalidateEditorialIndexCache, jsonError, runPaperRadio } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; agent?: "codex" | "claude"; dry_run?: boolean };
    const args = ["run-episode", "--episode-path", body.episode_path ?? "", "--agent", body.agent ?? "codex"];
    if (body.dry_run) args.push("--dry-run");
    const stdout = await runPaperRadio(args);
    invalidateEditorialIndexCache();
    return Response.json(stdout ? JSON.parse(stdout) : { ok: true });
  } catch (error) {
    return jsonError(error);
  }
}
