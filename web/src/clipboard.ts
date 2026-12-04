// Copy a link and say so with a toast (design 32 section 7.5: Copy the room link and Copy a
// permalink both answer "Link copied"). Where the browser refuses the clipboard the toast shows
// the link itself, so it can still be copied by hand (design 33 section 7.13).
import { i18n } from './i18n'
import { toast } from './toast'

export async function copyLink(url: string): Promise<boolean> {
  const done = await navigator.clipboard.writeText(url).then(
    () => true,
    () => false,
  )
  toast(done ? i18n.global.t('room.link_copied') : i18n.global.t('room.link_refused', { url }))
  return done
}
