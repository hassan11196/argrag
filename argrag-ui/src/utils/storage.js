const STORAGE_KEY = 'argrag_chat_history';

export const storage = {
  // Get all chats from localStorage
  getAllChats: () => {
    try {
      const data = localStorage.getItem(STORAGE_KEY);
      return data ? JSON.parse(data) : [];
    } catch (error) {
      console.error('Error loading chats:', error);
      return [];
    }
  },

  // Save a new chat
  saveChat: (chat) => {
    try {
      const chats = storage.getAllChats();
      const newChat = {
        id: Date.now(),
        timestamp: new Date().toISOString(),
        ...chat,
      };
      chats.unshift(newChat); // Add to beginning
      localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
      return newChat;
    } catch (error) {
      console.error('Error saving chat:', error);
      throw error;
    }
  },

  // Delete a specific chat
  deleteChat: (chatId) => {
    try {
      const chats = storage.getAllChats();
      const filtered = chats.filter((chat) => chat.id !== chatId);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered));
      return filtered;
    } catch (error) {
      console.error('Error deleting chat:', error);
      throw error;
    }
  },

  // Delete all chats
  deleteAllChats: () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (error) {
      console.error('Error deleting all chats:', error);
      throw error;
    }
  },

  // Update an existing chat
  updateChat: (chatId, updates) => {
    try {
      const chats = storage.getAllChats();
      const index = chats.findIndex((chat) => chat.id === chatId);
      if (index !== -1) {
        chats[index] = { ...chats[index], ...updates };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
        return chats[index];
      }
      return null;
    } catch (error) {
      console.error('Error updating chat:', error);
      throw error;
    }
  },
};

export default storage;
