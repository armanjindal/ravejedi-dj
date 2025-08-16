# The Vibe MCP Server

**Interactive DJ Setlist Creation** - MCP server for Firebase-powered iterative playlist building with energy flow analysis, chat-influenced recommendations, and version management.

## 🎛️ **What This Does**

Create and manage DJ setlists iteratively with:
- **Multiple setlist versions** per event
- **Energy curve analysis** and transition recommendations  
- **Chat history** that influences setlist changes
- **Track management** (add, remove, reorder)
- **BPM/Key/Energy** metadata tracking

## Setup with Environment Variables

### 1. Extract your Firebase credentials:

```bash
python -c "
import json
with open('firebase-service-account.json', 'r') as f:
    data = json.load(f)
print('GOOGLE_CLOUD_PROJECT=\"' + data['project_id'] + '\"')
print('FIREBASE_SERVICE_ACCOUNT_KEY_JSON=\\'' + json.dumps(data) + '\\'')
"
```

### 2. Configure your MCP client:

For **Claude Desktop** or **Cursor**, add to your MCP configuration:

```json
{
  "mcpServers": {
    "the-vibe-mcp": {
      "command": "python",
      "args": ["server.py"],
      "cwd": "/Users/armanjindal/Desktop/the-vibe-mcp",
      "env": {
        "GOOGLE_CLOUD_PROJECT": "your-project-id",
        "FIREBASE_SERVICE_ACCOUNT_KEY_JSON": "your-service-account-json"
      }
    }
  }
}
```

## 🎵 **Available Tools**

### **Event Management**
- `create_event()` - Create new DJ events with venue, date, vibes, context
- `get_events()` - List events (optionally filter by DJ)

### **Setlist Creation & Management**
- `create_setlist_version()` - Create new setlist version with tracks and reasoning
- `add_track_to_setlist()` - Add track at specific position with transition notes
- `remove_track_from_setlist()` - Remove track from setlist
- `reorder_setlist_tracks()` - Move tracks between positions
- `get_current_setlist()` - Get current setlist with metadata

### **Analysis & Recommendations**  
- `analyze_setlist_energy_flow()` - Analyze energy transitions and get recommendations
- `add_chat_message()` - Track chat messages that influence setlist changes

## 🎚️ **Workflow Example**

```javascript
// 1. Create an event
create_event({
  dj_id: "user123",
  name: "Sunset Rooftop Session", 
  venue: "Sky Terrace",
  vibes: "Deep house progression to techno peak",
  date: "2024-08-20T20:00:00Z",
  duration: 120
})

// 2. Create initial setlist
create_setlist_version({
  event_id: "event456",
  tracks: [
    {
      id: "track1", title: "Deep Start", artist: "Artist A",
      bpm: 118, key: "Am", energy: 0.3, genre: ["deep house"]
    },
    // ... more tracks
  ],
  reasoning: "Starting mellow, building to peak around track 8"
})

// 3. Add tracks iteratively
add_track_to_setlist({
  event_id: "event456",
  track: { title: "Energy Boost", bpm: 124, energy: 0.7 },
  position: 5,
  transition_note: "Key match - smooth BPM increase"
})

// 4. Analyze and optimize
analyze_setlist_energy_flow("event456")
// Returns energy curve analysis and transition recommendations
```

## 🔥 **Schema Support**

Supports full TypeScript schema with:
- **Track metadata**: BPM, key, energy, genre, duration
- **Event context**: Venue, vibes, duration, chat history  
- **Setlist versions**: Multiple iterations with reasoning
- **Energy curves**: Automatic calculation from track energy
- **Chat influence**: Track which messages influenced changes

## Security

✅ Environment variables keep credentials secure  
✅ No sensitive files in your codebase  
✅ Works with all MCP clients
