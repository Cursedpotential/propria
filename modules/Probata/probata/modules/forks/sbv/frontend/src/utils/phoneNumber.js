export function formatSinglePhoneNumber(number) {
  if (!number) return 'Unknown'

  const digits = number.replace(/\D/g, '')
  if (digits.length === 11 && digits.startsWith('1')) {
    return `+1 (${digits.slice(1, 4)}) ${digits.slice(4, 7)}-${digits.slice(7)}`
  }
  if (digits.length === 10) {
    return `(${digits.slice(0, 3)}) ${digits.slice(3, 6)}-${digits.slice(6)}`
  }
  if (digits.length > 10) {
    return `+${digits.slice(0, -10)} ${digits.slice(-10, -7)} ${digits.slice(-7, -4)} ${digits.slice(-4)}`
  }
  return number
}

export function formatConversationAddress(address) {
  if (!address) return 'Unknown'
  // Upstream imports use comma-separated groups. Retained conversations use tildes.
  return address.split(/[,~]/).map(part => formatSinglePhoneNumber(part.trim())).join(', ')
}
