/** The accept page of an invite on this origin (design 33 section 7.12), for the owner to send. */
export function inviteLink(inviteId: string, origin = window.location.origin): string {
  return `${origin}/invites/${encodeURIComponent(inviteId)}`
}
