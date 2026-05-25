import { jsonError, runPaperRadioJson } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; require_audio_review?: boolean };
    const args = ["validate-episode", "--episode-path", body.episode_path ?? ""];
    if (body.require_audio_review) args.push("--require-audio-review");
    return Response.json(await runPaperRadioJson(args));
  } catch (error) {
    return jsonError(error);
  }
}
