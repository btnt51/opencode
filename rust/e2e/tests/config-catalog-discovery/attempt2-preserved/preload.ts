if (process.env.HOME !== undefined || process.env.CODEX_HOME !== undefined) {
  throw new Error("isolated launcher environment is incomplete")
}

for (const name of ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AZURE_CLIENT_ID", "AZURE_TENANT_ID", "GOOGLE_APPLICATION_CREDENTIALS", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"]) {
  if (process.env[name] !== undefined) throw new Error("unexpected inherited credential environment")
}
