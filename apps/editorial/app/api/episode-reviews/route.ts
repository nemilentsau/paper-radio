import { jsonError, runPaperRadioJson } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; status?: string; notes?: string };
    const row = await runPaperRadioJson([
      "editorial-save-episode-review",
      "--episode-path",
      body.episode_path ?? "",
      "--status",
      body.status ?? "",
      "--notes",
      body.notes ?? "",
    ], { invalidateIndex: true });
    return Response.json(row);
  } catch (error) {
    return jsonError(error);
  }
}
