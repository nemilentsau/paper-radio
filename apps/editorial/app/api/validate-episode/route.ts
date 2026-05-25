import { jsonError, runPaperRadio } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; require_audio_review?: boolean };
    const args = ["validate-episode", "--episode-path", body.episode_path ?? ""];
    if (body.require_audio_review) args.push("--require-audio-review");
    const stdout = await runPaperRadio(args);
    return Response.json(JSON.parse(stdout));
  } catch (error) {
    return jsonError(error);
  }
}

