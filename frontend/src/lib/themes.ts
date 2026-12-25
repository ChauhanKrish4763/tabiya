export type BoardTheme = { id: string; name: string; light: string; dark: string; img?: string; group: 'Flat' | 'Natural' | 'Lichess' }
const flat = (id: string, name: string, light: string, dark: string): BoardTheme => ({ id, name, light, dark, group: 'Flat' })
const t = (id: string, name: string, light: string, dark: string): BoardTheme => ({ id, name, light, dark, img: `/boards/${id}.webp`, group: 'Natural' })
const li = (file: string, name: string, light: string, dark: string, ext = 'webp'): BoardTheme => ({ id: `li-${file}`, name, light, dark, img: `/boards/li-${file}.${ext}`, group: 'Lichess' })
export const BOARDS: BoardTheme[] = [
  flat('clay', 'Clay', '#ffe6c7', '#dc8455'), flat('honey', 'Honey', '#fff0cc', '#e3aa4a'), flat('cocoa', 'Cocoa', '#f3dcbf', '#9c6146'), flat('berry', 'Raspberry', '#ffe4d8', '#c4607a'),
  flat('leaf', 'Leaf', '#fbeccf', '#7d9f68'), flat('dusk', 'Dusk', '#d9b6a6', '#6d4152'),
  flat('classic', 'Classic brown', '#f0d9b5', '#b58863'), flat('garden', 'Garden green', '#edefe1', '#85a77b'), flat('tournament', 'Tournament', '#eeeed2', '#5f8a4b'), flat('harbour', 'Harbour', '#dfe6ec', '#5f86a8'),
  flat('midnight', 'Midnight', '#8b98ad', '#3d485e'), flat('plum', 'Plum', '#e9dfe8', '#8a6b91'), flat('custom', 'Your colours', '', ''),
  t('walnut', 'Walnut', '#e3c69a', '#8a5a3a'), t('maple', 'Maple', '#f0dcb6', '#c08c56'), t('rosewood', 'Rosewood', '#dfb990', '#6f3328'),
  t('ebony', 'Ebony', '#cdb592', '#43342c'), t('marble', 'Marble', '#eceae4', '#7d8a86'), t('verde', 'Verde marble', '#e6e8dc', '#3f6b57'),
  t('slate', 'Slate', '#b9c1c7', '#5b6873'), t('sandstone', 'Sandstone', '#ead9bd', '#b98d67'), t('canvas', 'Blue canvas', '#e8e4d8', '#7291a8'),
  li('horsey', 'Horsey', '#f7ebd8', '#906748'), li('maple', 'Maple', '#dfbe92', '#b46e3a'), li('maple2', 'Maple 2', '#dcbf95', '#a97557'), li('wood', 'Wood', '#d7a05a', '#9b5823'), li('wood2', 'Wood 2', '#977c4e', '#775d2f'),
  li('wood3', 'Wood 3', '#bbaf9f', '#825f38'), li('wood4', 'Wood 4', '#be9b65', '#865a36'), li('leather', 'Leather', '#cdcdc5', '#c08b12'), li('pink-pyramid', 'Pink pyramid', '#edeebf', '#f17575'),
  li('green-plastic', 'Green plastic', '#f1f6b2', '#59935d'), li('ic', 'IC', '#ececec', '#c1c18e'), li('olive', 'Olive', '#ada694', '#837c69'), li('marble', 'Green marble', '#7d957f', '#617861'),
  li('blue-marble', 'Blue marble', '#e5dfd3', '#959faf'), li('blue2', 'Blue 2', '#8196ac', '#5f7589'), li('blue3', 'Blue 3', '#c1ccd6', '#4675a8'), li('canvas2', 'Canvas', '#cbcedf', '#72829c'),
  li('ncf-board', 'NCF', '#bbcfff', '#5477ca'), li('purple-diag', 'Purple diagonal', '#e2d8ed', '#977bb2'), li('grey', 'Grey', '#a8a8a8', '#878787'), li('metal', 'Metal', '#b0b0b0', '#7a7a7a'), li('newspaper', 'Newspaper', '#e6e6e6', '#b5b5b5', 'svg'),
]
export const PIECE_GROUPS: [string, [string, string][]][] = [
  ['Cartoon', [['rhosgfx', 'Rhos'], ['horsey', 'Horsey'], ['kiwen-suwi', 'Kiwen Suwi'], ['totoy', 'Totoy'], ['xkcd', 'xkcd'], ['pixel', 'Pixel'], ['papercut', 'Papercut'], ['anarcandy', 'Anarcandy']]],
  ['Classic', [['staunty', 'Staunty'], ['maestro', 'Maestro'], ['tatiana', 'Tatiana'], ['cburnett', 'Cburnett'], ['merida', 'Merida'], ['chessnut', 'Chessnut'], ['fresca', 'Fresca'], ['cardinal', 'Cardinal'], ['gioco', 'Gioco'], ['mpchess', 'MP Chess'],
    ['cooke', 'Cooke'], ['caliente', 'Caliente'], ['california', 'California'], ['icpieces', 'IC'], ['pirouetti', 'Pirouetti']]],
  ['Fancy', [['fantasy', 'Fantasy'], ['spatial', 'Spatial'], ['celtic', 'Celtic'], ['chessboart', 'Chessboart'], ['dubrovny', 'Dubrovny'], ['firi', 'Firi']]],
  ['Minimal', [['shapes', 'Shapes'], ['letter', 'Letters']]],
]
/** One tap for board, pieces and sound together. */
export const LOOKS = [
  { id: 'toybox', name: 'Toybox', board: 'clay', pieces: 'rhosgfx', sound: 'toy' }, { id: 'club', name: 'Club night', board: 'walnut', pieces: 'staunty', sound: 'wood' },
  { id: 'lichess', name: 'Lichess', board: 'classic', pieces: 'cburnett', sound: 'sfx' }, { id: 'arcade', name: 'Arcade', board: 'berry', pieces: 'pixel', sound: 'nes' },
  { id: 'doodle', name: 'Doodle', board: 'li-horsey', pieces: 'horsey', sound: 'soft' }, { id: 'recital', name: 'Recital', board: 'cocoa', pieces: 'maestro', sound: 'piano' },
] as const
/** Arrow and square colours for user annotations. Green is the reference teal. */
export const BRUSH = { green: '#1d6a55', red: '#b3302b', blue: '#1f63a8', yellow: '#c98a06' } as const
export const boardOf = (id: string, custom: { light: string; dark: string }): BoardTheme => {
  const b = BOARDS.find(x => x.id === id) ?? BOARDS[0]
  return b.id === 'custom' ? { ...b, ...custom } : b
}
