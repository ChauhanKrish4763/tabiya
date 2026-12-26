/** Resolves when the pictures can be drawn, or after two seconds on a poor connection. */
export const soon = (pictures: HTMLImageElement[]): Promise<unknown> =>
  Promise.race([Promise.allSettled(pictures.map(i => i.decode())), new Promise(f => setTimeout(f, 2000))])
