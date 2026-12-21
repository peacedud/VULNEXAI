import { cpSync } from "node:fs";
cpSync("node_modules/monaco-editor/min/vs", "public/vs", { recursive: true });
