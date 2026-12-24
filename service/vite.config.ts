import workersLint from "@cloudflare/oxlint-config/vite-plus";
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig({
	plugins: [cloudflare()],
	fmt: { useTabs: true, ignorePatterns: ["public/**", "README.md"] },
	lint: {
		extends: [workersLint],
		env: workersLint.env,
		ignorePatterns: [...workersLint.ignorePatterns, "public/**"],
		options: { typeAware: true, typeCheck: true },
		overrides: [
			{
				// `import * as entrypoint` lets defineConfig infer the Worker's types.
				// cf only reads the entrypoint's path and doesn't load the module.
				files: ["cloudflare.config.ts"],
				rules: { "import/no-namespace": "off" },
			},
			{
				// Tests read answers whose shape the test itself checks.
				files: ["test/**"],
				rules: {
					"typescript/no-unsafe-type-assertion": "off",
					"unicorn/consistent-function-scoping": "off",
					"quality/no-conditional-empty-object-spread": "off",
					"quality/no-unsafe-dictionary-type": "off",
					"quality/no-chained-type-assertions": "off",
					"typescript/no-unnecessary-type-assertion": "off",
					"typescript/no-non-null-assertion": "off",
					"typescript/no-unsafe-assignment": "off",
				},
			},
			{
				// Workers Logs captures console output from the Worker.
				files: ["src/**"],
				rules: {
					// `auth.need()` and `passes.hook()` say where they come from.
					"import/no-namespace": "off",
					"@nkzw/no-instanceof": "off",
					"no-console": ["error", { allow: ["log", "warn", "error"] }],
				},
			},
		],
	},
});
