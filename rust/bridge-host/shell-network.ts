import { Effect, Exit, Scope } from "effect"
import { SandboxNetwork } from "../../packages/core/src/sandbox/network"

export class ShellNetwork {
  private readonly leases = new Map<string, Scope.Closeable>()

  async open(policy: SandboxNetwork.Policy) {
    const scope = await Effect.runPromise(Scope.make())
    try {
      const broker = await Effect.runPromise(SandboxNetwork.makeBroker(policy).pipe(Scope.provide(scope)))
      const lease = crypto.randomUUID()
      this.leases.set(lease, scope)
      return { lease, root: broker.root }
    } catch (error) {
      await Effect.runPromise(Scope.close(scope, Exit.void)).catch(() => {})
      throw error
    }
  }

  async close(lease: string) {
    const scope = this.leases.get(lease)
    if (!scope) return false
    this.leases.delete(lease)
    await Effect.runPromise(Scope.close(scope, Exit.void))
    return true
  }

  async shutdown() {
    const results = await Promise.allSettled([...this.leases.keys()].map((lease) => this.close(lease)))
    if (results.some((result) => result.status === "rejected")) throw new Error("Network lease cleanup failed")
  }
}
