import { io } from 'socket.io-client'
import { BASE_URL } from './api'

export function subscribeToVetUpdates(onUpdate, onConnectionChange) {
  const socket = io(BASE_URL, {
    autoConnect: false,
    transports: ['websocket'],
    withCredentials: true,
  })
  const handleConnect = () => {
    onConnectionChange(true)
    socket.emit('join_room', { room: 'vet_updates' })
  }
  const handleDisconnect = () => onConnectionChange(false)

  socket.on('connect', handleConnect)
  socket.on('disconnect', handleDisconnect)
  socket.on('connect_error', handleDisconnect)
  socket.on('consultation_update', onUpdate)
  socket.connect()

  return () => {
    socket.off('connect', handleConnect)
    socket.off('disconnect', handleDisconnect)
    socket.off('connect_error', handleDisconnect)
    socket.off('consultation_update', onUpdate)
    socket.disconnect()
  }
}