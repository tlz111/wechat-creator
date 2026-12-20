import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { dirname, join, sep } from 'node:path'

export const name = 'wechat-creator'
export const inject = ['skills']

const SKILL_NAME = 'wechat-creator'
const ASSET_ROOT = dirname(fileURLToPath(new URL('./assets/SKILL.md', import.meta.url)))
const SKILL_PATH = join(ASSET_ROOT, 'SKILL.md')

/**
 * Read the skill's YAML frontmatter and body.
 * The plugin intentionally has no YAML dependency; the bundled skill uses
 * a single-line description, so a small parser is enough here.
 */
function parseSkill(raw, path) {
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw)
  if (!frontmatter) {
    throw new Error(`wechat-creator: ${path} has no YAML frontmatter`)
  }
  const description = /^description:\s*(.+)$/m.exec(frontmatter[1])?.[1]?.trim()
  if (!description) {
    throw new Error(`wechat-creator: ${path} has no description`)
  }
  return {
    description,
    content: raw.slice(frontmatter[0].length).trim(),
  }
}

/**
 * Register the wechat-creator skill from the bundled assets directory.
 * The provider reads SKILL.md on demand so local edits are visible on the
 * next load, mirroring the behavior of the shipped filesystem provider.
 */
export function apply(ctx) {
  ctx.skills.registerProvider((control) => ({
    name: SKILL_NAME,
    async list() {
      try {
        const raw = await readFile(SKILL_PATH, 'utf8')
        const skill = parseSkill(raw, SKILL_PATH)
        return {
          candidates: [
            {
              name: SKILL_NAME,
              description: skill.description,
              invocation: {
                modelInvocable: true,
                userInvocable: true,
              },
              provider: SKILL_NAME,
              source: 'custom',
              rank: 300,
              path: SKILL_PATH,
              resourceBase: {
                kind: 'directory',
                path: ASSET_ROOT.split(sep).join('/'),
              },
              locator: SKILL_PATH,
            },
          ],
          complete: true,
        }
      } catch (error) {
        control.invalidate()
        return { candidates: [], complete: false }
      }
    },
    async get(candidate) {
      const raw = await readFile(SKILL_PATH, 'utf8')
      const skill = parseSkill(raw, SKILL_PATH)
      const { rank: _rank, locator: _locator, ...summary } = candidate
      return {
        ...summary,
        content: skill.content,
      }
    },
  }))
}
