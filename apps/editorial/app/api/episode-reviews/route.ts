import { invalidateEditorialIndexCache, jsonError, runPaperRadio } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { episode_path?: string; status?: string; notes?: string };
    const stdout = await runPaperRadio([
      "editorial-save-episode-review",
      "--episode-path",
      body.episode_path ?? "",
      "--status",
      body.status ?? "",
      "--notes",
      body.notes ?? "",
    ]);
    invalidateEditorialIndexCache();
    return Response.json(JSON.parse(stdout));
  } catch (error) {
    return jsonError(error);
  }
}
