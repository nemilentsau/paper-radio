import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import type { EditorialIndex } from "./types";

const execFileAsync = promisify(execFile);
const EDITORIAL_INDEX_CACHE_MS = 5000;

export const repoRoot = path.resolve(process.cwd(), "../..");

let editorialIndexCache: { value: EditorialIndex; expiresAt: number } | null = null;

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

export async function runPaperRadioJson<T = unknown>(
  args: string[],
  { invalidateIndex = false, defaultValue }: { invalidateIndex?: boolean; defaultValue?: T } = {},
): Promise<T> {
  const stdout = await runPaperRadio(args);
  if (invalidateIndex) invalidateEditorialIndexCache();
  if (!stdout.trim()) {
    if (defaultValue !== undefined) return defaultValue;
    throw new PythonCommandError("Python command returned empty JSON output", "", stdout);
  }
  return JSON.parse(stdout) as T;
}

export function invalidateEditorialIndexCache() {
  editorialIndexCache = null;
}

export async function getEditorialIndex({ force = false }: { force?: boolean } = {}): Promise<EditorialIndex> {
  if (!force && editorialIndexCache && editorialIndexCache.expiresAt > Date.now()) {
    return editorialIndexCache.value;
  }
  const stdout = await runPaperRadio(["editorial-index"]);
  const value = JSON.parse(stdout) as EditorialIndex;
  editorialIndexCache = { value, expiresAt: Date.now() + EDITORIAL_INDEX_CACHE_MS };
  return value;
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
