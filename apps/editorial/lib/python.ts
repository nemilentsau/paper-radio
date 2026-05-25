import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import type { EditorialIndex } from "./types";

const execFileAsync = promisify(execFile);

export const repoRoot = path.resolve(process.cwd(), "../..");

export class PythonCommandError extends Error {
  constructor(
    message: string,
    readonly stderr: string,
    readonly stdout: string,
  ) {
    super(message);
  }
}

export async function runPaperRadio(args: string[]) {
  try {
    const result = await execFileAsync("uv", ["run", "paper-radio", ...args], {
      cwd: repoRoot,
      maxBuffer: 1024 * 1024 * 20,
    });
    return result.stdout;
  } catch (error) {
    const commandError = error as { message?: string; stderr?: string; stdout?: string };
    throw new PythonCommandError(
      commandError.message ?? "Python command failed",
      commandError.stderr ?? "",
      commandError.stdout ?? "",
    );
  }
}

export async function getEditorialIndex(): Promise<EditorialIndex> {
  const stdout = await runPaperRadio(["editorial-index"]);
  return JSON.parse(stdout) as EditorialIndex;
}

export function jsonError(error: unknown) {
  if (error instanceof PythonCommandError) {
    return Response.json(
      { error: error.message, stderr: error.stderr, stdout: error.stdout },
      { status: 500 },
    );
  }
  return Response.json({ error: error instanceof Error ? error.message : "Unknown error" }, { status: 500 });
}

