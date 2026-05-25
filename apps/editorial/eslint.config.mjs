import nextConfig from "eslint-config-next";

const eslintConfig = [
  ...nextConfig,
  {
    ignores: [".next/**", ".next-dev/**", ".next-build/**", "next-env.d.ts"],
  },
];

export default eslintConfig;
