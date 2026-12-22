import { isAbsolute, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createUserMessage } from '@deepseek-ai/dsh-llm'
import { apply as provideSkills } from '@deepseek-ai/dsh-skill-filesystem'

export const name = 'repo-fieldbook'
export const inject = ['skills']
const hook = fileURLToPath(new URL('../.src/scripts/run-client-hook.py', import.meta.url))

export function apply(ctx) {
  provideSkills(ctx, {
    providerName: name, includeDefaultRoots: false, watch: false,
    bundledSkillDir: fileURLToPath(new URL('../skills/', import.meta.url)),
  })
  if (process.platform !== 'win32') {
    ctx.inject(['agents', 'tools', 'shell', 'workingDirectory', 'sandboxPolicy'], installHooks)
  }
}

function installHooks(ctx) {
  const pending = new WeakMap()

  async function run(agent, signal, event, edits) {
    const { session } = agent
    try {
      if (signal?.aborted || ctx.workingDirectory.host(session)) return
      const cwd = ctx.workingDirectory.get(session)
      const policy = ctx.sandboxPolicy.resolve({ session })
      if (!isAbsolute(cwd) || !isAbsolute(policy.workspaceRoot)) return
      if (edits && (edits.cwd !== cwd || !['workspace-write', 'danger-full-access'].includes(policy.mode))) return
      // 只传宿主已确认的路径。笔记内容、工具输出和用户消息都留在会话内。
      const spec = ctx.shell.resolve({
        command: 'python3 -I "$REPO_FIELDBOOK_HOOK" --dsh --event ' + event,
        env: { REPO_FIELDBOOK_HOOK: hook },
        workdir: cwd, sandboxPolicy: policy, signal, timeoutMs: edits ? 30000 : 10000,
        stdin: JSON.stringify({ cwd, workspacePaths: [policy.workspaceRoot], edits: edits?.files }),
      })
      const process = await ctx.shell.execute(spec)
      const result = await process.result()
      if (signal?.aborted || result.aborted) return
      if (result.exitCode !== 0 || result.timedOut || result.stdout.truncated) throw new Error()
      const { context, failed } = JSON.parse(result.stdout.text)
      if (failed) throw new Error()
      if (!edits && context && !ctx.workingDirectory.host(session) && ctx.workingDirectory.get(session) === cwd) {
        agent.inject(createUserMessage({
          content: [{ type: 'text', text: context }],
          source: { kind: name, form: 'notice', summary: 'RepoFieldbook' },
        }))
      }
    } catch {
      if (!signal?.aborted) ctx.logger.warn('RepoFieldbook: optional %s hook failed', event)
    }
  }

  ctx.on('agent/created', ({ agent, signal }) =>
    run(agent, signal, agent.session.header.origin === 'subagent' ? 'subagent-start' : 'session-start'))

  // tools/result 是同步通知。仅合并本轮已完成的直接写入，等宿主收尾时再刷新。
  ctx.on('tools/result', (exec, result) => {
    const { agent, name: tool } = exec
    if (!agent || exec.parent || exec.host || exec.signal.aborted || result.isError !== false) return
    if (tool !== 'write' && tool !== 'edit') return
    const path = result.value?.path
    if (typeof path !== 'string' || !isAbsolute(path) || !path.endsWith('.md') || !path.includes(sep + '.repo-fieldbook' + sep)) return
    if (ctx.workingDirectory.host(agent.session)) return
    const cwd = ctx.workingDirectory.get(agent.session)
    if (ctx.sandboxPolicy.resolve({ session: agent.session }).mode === 'read-only') return
    if (pending.get(agent)?.cwd !== cwd) pending.set(agent, { cwd, files: [] })
    pending.get(agent).files.push({ tool, path })
  })
  ctx.on('agent/turn-stopping', async ({ agent, signal }) => {
    const edits = pending.get(agent)
    pending.delete(agent)
    if (edits) await run(agent, signal, 'post-tool-use', edits)
  })
  ctx.on('agent/status', ({ agent, status }) => {
    if (status === 'idle') pending.delete(agent)
  })
}
