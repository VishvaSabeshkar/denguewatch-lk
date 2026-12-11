export async function loadJson<T>(path: string): Promise<T> {
  const res = await fetch(`${import.meta.env.BASE_URL}${path}`, { cache: 'no-cache' })
  if (!res.ok) {
    throw new Error(`Could not load ${path} (HTTP ${res.status})`)
  }
  return (await res.json()) as T
}