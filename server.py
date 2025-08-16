import os
import json
from typing import List, Dict, Any
from fastmcp import FastMCP
import firebase_admin
from firebase_admin import credentials, firestore

mcp = FastMCP("TheVibeMCPServer")

# Initialize Firebase
def init_firebase():
    if not firebase_admin._apps:
        # Try environment variables first (recommended for MCP)
        google_cloud_project = os.getenv("GOOGLE_CLOUD_PROJECT")
        firebase_service_account_key = os.getenv("FIREBASE_SERVICE_ACCOUNT_KEY_JSON")
        
        if google_cloud_project and firebase_service_account_key:
            # Use environment variables
            service_account_info = json.loads(firebase_service_account_key)
            cred = credentials.Certificate(service_account_info)
            firebase_admin.initialize_app(cred, {'projectId': google_cloud_project})
        
        elif google_cloud_project:
            # Use project ID with service account file
            script_dir = os.path.dirname(os.path.abspath(__file__))
            service_account_path = os.path.join(script_dir, "firebase-service-account.json")
            
            if os.path.exists(service_account_path):
                cred = credentials.Certificate(service_account_path)
                firebase_admin.initialize_app(cred, {'projectId': google_cloud_project})
            else:
                firebase_admin.initialize_app(options={'projectId': google_cloud_project})
        
        else:
            # Fallback: try service account file
            script_dir = os.path.dirname(os.path.abspath(__file__))
            service_account_path = os.path.join(script_dir, "firebase-service-account.json")
            
            if os.path.exists(service_account_path):
                with open(service_account_path, 'r') as f:
                    service_account_info = json.load(f)
                cred = credentials.Certificate(service_account_path)
                firebase_admin.initialize_app(cred, {'projectId': service_account_info.get('project_id')})
            else:
                firebase_admin.initialize_app()
    
    return firestore.client()

# Event Management Tools

@mcp.tool
def create_event(
    dj_id: str,
    name: str, 
    date: str,  # ISO format
    venue: str,
    duration: int,  # minutes
    vibes: str,
    context: str
) -> Dict[str, Any]:
    """
    Create a new DJ event for setlist planning.
    
    Args:
        dj_id: DJ's user ID
        name: Event name
        date: Event date (ISO format)
        venue: Venue name
        duration: Event duration in minutes
        vibes: Desired vibes/mood
        context: Additional context for the event
    
    Returns:
        Created event with ID
    """
    try:
        db = init_firebase()
        from datetime import datetime
        
        now = datetime.now()
        event_data = {
            'djId': dj_id,
            'name': name,
            'date': datetime.fromisoformat(date.replace('Z', '+00:00')),
            'venue': venue,
            'duration': duration,
            'vibes': vibes,
            'context': context,
            'created': now,
            'setlistVersions': [],
            'chatHistory': []
        }
        
        doc_ref = db.collection('events').add(event_data)
        event_data['id'] = doc_ref[1].id
        
        return {
            "success": True,
            "event": event_data,
            "message": f"Created event '{name}' at {venue}"
        }
    
    except Exception as e:
        return {"error": f"Failed to create event: {str(e)}"}

@mcp.tool
def get_events(dj_id: str = None, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get events, optionally filtered by DJ.
    
    Args:
        dj_id: Optional DJ ID to filter events
        limit: Maximum number of events to return
    
    Returns:
        List of events
    """
    try:
        db = init_firebase()
        events_ref = db.collection('events')
        
        if dj_id:
            events_ref = events_ref.where('djId', '==', dj_id)
        
        docs = events_ref.order_by('created', direction='DESCENDING').limit(limit).stream()
        
        events = []
        for doc in docs:
            event_data = doc.to_dict()
            event_data['id'] = doc.id
            # Convert timestamps for JSON serialization
            if 'created' in event_data:
                event_data['created'] = event_data['created'].isoformat() if hasattr(event_data['created'], 'isoformat') else str(event_data['created'])
            if 'date' in event_data:
                event_data['date'] = event_data['date'].isoformat() if hasattr(event_data['date'], 'isoformat') else str(event_data['date'])
            events.append(event_data)
        
        return events
    
    except Exception as e:
        return [{"error": f"Failed to fetch events: {str(e)}"}]

# Setlist Management Tools

@mcp.tool
def create_setlist_version(
    event_id: str,
    tracks: List[Dict[str, Any]],
    transition_notes: List[str] = None,
    reasoning: str = "",
    chat_context: List[str] = None
) -> Dict[str, Any]:
    """
    Create a new setlist version for an event.
    
    Args:
        event_id: Event ID to add setlist to
        tracks: List of track objects with id, title, artist, bpm, key, energy, etc.
        transition_notes: Notes for transitions between tracks
        reasoning: Explanation for this setlist version
        chat_context: Chat messages that influenced this version
    
    Returns:
        Created setlist version
    """
    try:
        db = init_firebase()
        from datetime import datetime
        import uuid
        
        # Calculate energy curve from track energy values
        energy_curve = [track.get('energy', 0.5) for track in tracks]
        
        setlist_version = {
            'id': str(uuid.uuid4()),
            'version': 1,  # Will be updated based on existing versions
            'tracks': tracks,
            'transitionNotes': transition_notes or [],
            'energyCurve': energy_curve,
            'reasoning': reasoning,
            'chatContext': chat_context or [],
            'createdAt': datetime.now(),
            'updatedAt': datetime.now()
        }
        
        # Get current event to determine version number
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        existing_versions = event_data.get('setlistVersions', [])
        setlist_version['version'] = len(existing_versions) + 1
        
        # Update event with new setlist version
        existing_versions.append(setlist_version)
        event_ref.update({
            'setlistVersions': existing_versions,
            'currentSetlistId': setlist_version['id'],
            'updated': datetime.now()
        })
        
        return {
            "success": True,
            "setlist": setlist_version,
            "message": f"Created setlist version {setlist_version['version']} for event"
        }
    
    except Exception as e:
        return {"error": f"Failed to create setlist version: {str(e)}"}

@mcp.tool
def add_track_to_setlist(
    event_id: str,
    track: Dict[str, Any],
    position: int = -1,
    transition_note: str = ""
) -> Dict[str, Any]:
    """
    Add a track to the current setlist of an event.
    
    Args:
        event_id: Event ID
        track: Track object with id, title, artist, bpm, key, energy, etc.
        position: Position to insert track (-1 for end)
        transition_note: Note for transition into this track
    
    Returns:
        Updated setlist
    """
    try:
        db = init_firebase()
        from datetime import datetime
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        setlist_versions = event_data.get('setlistVersions', [])
        current_setlist_id = event_data.get('currentSetlistId')
        
        if not current_setlist_id or not setlist_versions:
            return {"error": "No current setlist found. Create a setlist version first."}
        
        # Find current setlist version
        current_setlist = None
        for i, version in enumerate(setlist_versions):
            if version['id'] == current_setlist_id:
                current_setlist = version
                setlist_index = i
                break
        
        if not current_setlist:
            return {"error": "Current setlist version not found"}
        
        # Add track at specified position
        tracks = current_setlist['tracks']
        transition_notes = current_setlist['transitionNotes']
        
        if position == -1 or position >= len(tracks):
            tracks.append(track)
            transition_notes.append(transition_note)
        else:
            tracks.insert(position, track)
            transition_notes.insert(position, transition_note)
        
        # Recalculate energy curve
        energy_curve = [t.get('energy', 0.5) for t in tracks]
        
        # Update the setlist version
        setlist_versions[setlist_index].update({
            'tracks': tracks,
            'transitionNotes': transition_notes,
            'energyCurve': energy_curve,
            'updatedAt': datetime.now()
        })
        
        # Save back to event
        event_ref.update({
            'setlistVersions': setlist_versions,
            'updated': datetime.now()
        })
        
        return {
            "success": True,
            "tracks": tracks,
            "track_count": len(tracks),
            "message": f"Added '{track.get('title', 'Unknown')}' by {track.get('artist', 'Unknown')} to setlist"
        }
    
    except Exception as e:
        return {"error": f"Failed to add track: {str(e)}"}

@mcp.tool
def remove_track_from_setlist(
    event_id: str,
    track_position: int
) -> Dict[str, Any]:
    """
    Remove a track from the current setlist.
    
    Args:
        event_id: Event ID
        track_position: Position of track to remove (0-based)
    
    Returns:
        Updated setlist
    """
    try:
        db = init_firebase()
        from datetime import datetime
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        setlist_versions = event_data.get('setlistVersions', [])
        current_setlist_id = event_data.get('currentSetlistId')
        
        # Find current setlist version
        current_setlist = None
        for i, version in enumerate(setlist_versions):
            if version['id'] == current_setlist_id:
                current_setlist = version
                setlist_index = i
                break
        
        if not current_setlist:
            return {"error": "Current setlist version not found"}
        
        tracks = current_setlist['tracks']
        transition_notes = current_setlist['transitionNotes']
        
        if track_position < 0 or track_position >= len(tracks):
            return {"error": f"Invalid track position {track_position}"}
        
        # Remove track and corresponding transition note
        removed_track = tracks.pop(track_position)
        if track_position < len(transition_notes):
            transition_notes.pop(track_position)
        
        # Recalculate energy curve
        energy_curve = [t.get('energy', 0.5) for t in tracks]
        
        # Update the setlist version
        setlist_versions[setlist_index].update({
            'tracks': tracks,
            'transitionNotes': transition_notes,
            'energyCurve': energy_curve,
            'updatedAt': datetime.now()
        })
        
        # Save back to event
        event_ref.update({
            'setlistVersions': setlist_versions,
            'updated': datetime.now()
        })
        
        return {
            "success": True,
            "removed_track": removed_track,
            "tracks": tracks,
            "track_count": len(tracks),
            "message": f"Removed '{removed_track.get('title', 'Unknown')}' from setlist"
        }
    
    except Exception as e:
        return {"error": f"Failed to remove track: {str(e)}"}

@mcp.tool
def reorder_setlist_tracks(
    event_id: str,
    from_position: int,
    to_position: int
) -> Dict[str, Any]:
    """
    Reorder tracks in the current setlist.
    
    Args:
        event_id: Event ID
        from_position: Current position of track (0-based)
        to_position: New position for track (0-based)
    
    Returns:
        Updated setlist
    """
    try:
        db = init_firebase()
        from datetime import datetime
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        setlist_versions = event_data.get('setlistVersions', [])
        current_setlist_id = event_data.get('currentSetlistId')
        
        # Find current setlist version
        current_setlist = None
        for i, version in enumerate(setlist_versions):
            if version['id'] == current_setlist_id:
                current_setlist = version
                setlist_index = i
                break
        
        if not current_setlist:
            return {"error": "Current setlist version not found"}
        
        tracks = current_setlist['tracks']
        transition_notes = current_setlist['transitionNotes']
        
        if from_position < 0 or from_position >= len(tracks) or to_position < 0 or to_position >= len(tracks):
            return {"error": "Invalid track positions"}
        
        # Move track and corresponding transition note
        track = tracks.pop(from_position)
        tracks.insert(to_position, track)
        
        if from_position < len(transition_notes):
            note = transition_notes.pop(from_position)
            if to_position < len(transition_notes):
                transition_notes.insert(to_position, note)
            else:
                transition_notes.append(note)
        
        # Recalculate energy curve
        energy_curve = [t.get('energy', 0.5) for t in tracks]
        
        # Update the setlist version
        setlist_versions[setlist_index].update({
            'tracks': tracks,
            'transitionNotes': transition_notes,
            'energyCurve': energy_curve,
            'updatedAt': datetime.now()
        })
        
        # Save back to event
        event_ref.update({
            'setlistVersions': setlist_versions,
            'updated': datetime.now()
        })
        
        return {
            "success": True,
            "tracks": tracks,
            "message": f"Moved '{track.get('title', 'Unknown')}' from position {from_position} to {to_position}"
        }
    
    except Exception as e:
        return {"error": f"Failed to reorder tracks: {str(e)}"}

# Analysis Tools

@mcp.tool
def analyze_setlist_energy_flow(event_id: str) -> Dict[str, Any]:
    """
    Analyze the energy flow of the current setlist.
    
    Args:
        event_id: Event ID
    
    Returns:
        Energy analysis with recommendations
    """
    try:
        db = init_firebase()
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        setlist_versions = event_data.get('setlistVersions', [])
        current_setlist_id = event_data.get('currentSetlistId')
        
        # Find current setlist version
        current_setlist = None
        for version in setlist_versions:
            if version['id'] == current_setlist_id:
                current_setlist = version
                break
        
        if not current_setlist:
            return {"error": "Current setlist version not found"}
        
        tracks = current_setlist['tracks']
        energy_curve = current_setlist['energyCurve']
        
        if len(tracks) < 2:
            return {"message": "Need at least 2 tracks for energy analysis"}
        
        # Analyze energy flow
        analysis = {
            "total_tracks": len(tracks),
            "average_energy": sum(energy_curve) / len(energy_curve),
            "energy_range": [min(energy_curve), max(energy_curve)],
            "energy_curve": energy_curve,
            "energy_transitions": [],
            "recommendations": []
        }
        
        # Analyze transitions
        for i in range(len(energy_curve) - 1):
            transition = {
                "from_track": i,
                "to_track": i + 1,
                "energy_change": energy_curve[i + 1] - energy_curve[i],
                "from_title": tracks[i].get('title', 'Unknown'),
                "to_title": tracks[i + 1].get('title', 'Unknown')
            }
            analysis["energy_transitions"].append(transition)
            
            # Check for jarring transitions
            if abs(transition["energy_change"]) > 0.3:
                analysis["recommendations"].append(
                    f"Large energy jump between '{transition['from_title']}' and '{transition['to_title']}' ({transition['energy_change']:.2f})"
                )
        
        # Overall flow recommendations
        if analysis["average_energy"] < 0.3:
            analysis["recommendations"].append("Overall energy is quite low - consider adding some higher energy tracks")
        elif analysis["average_energy"] > 0.8:
            analysis["recommendations"].append("Very high energy set - consider some lower energy moments for contrast")
        
        return analysis
    
    except Exception as e:
        return {"error": f"Failed to analyze energy flow: {str(e)}"}

@mcp.tool
def get_current_setlist(event_id: str) -> Dict[str, Any]:
    """
    Get the current setlist for an event.
    
    Args:
        event_id: Event ID
    
    Returns:
        Current setlist with tracks and metadata
    """
    try:
        db = init_firebase()
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        setlist_versions = event_data.get('setlistVersions', [])
        current_setlist_id = event_data.get('currentSetlistId')
        
        if not current_setlist_id:
            return {
                "event_name": event_data.get('name'),
                "venue": event_data.get('venue'),
                "message": "No setlist created yet",
                "tracks": []
            }
        
        # Find current setlist version
        current_setlist = None
        for version in setlist_versions:
            if version['id'] == current_setlist_id:
                current_setlist = version
                break
        
        if not current_setlist:
            return {"error": "Current setlist version not found"}
        
        # Prepare response with track details
        setlist_summary = {
            "event_name": event_data.get('name'),
            "venue": event_data.get('venue'),
            "vibes": event_data.get('vibes'),
            "setlist_version": current_setlist['version'],
            "track_count": len(current_setlist['tracks']),
            "total_duration": sum(track.get('duration', 0) for track in current_setlist['tracks']),
            "tracks": current_setlist['tracks'],
            "energy_curve": current_setlist['energyCurve'],
            "reasoning": current_setlist.get('reasoning', ''),
        }
        
        return setlist_summary
    
    except Exception as e:
        return {"error": f"Failed to get current setlist: {str(e)}"}

@mcp.tool
def add_chat_message(
    event_id: str,
    role: str,  # 'user' or 'assistant'
    content: str,
    influenced_setlist_id: str = None
) -> Dict[str, Any]:
    """
    Add a chat message to an event's history.
    
    Args:
        event_id: Event ID
        role: 'user' or 'assistant'
        content: Message content
        influenced_setlist_id: Optional setlist ID this message influenced
    
    Returns:
        Success confirmation
    """
    try:
        db = init_firebase()
        from datetime import datetime
        import uuid
        
        chat_message = {
            'id': str(uuid.uuid4()),
            'role': role,
            'content': content,
            'timestamp': datetime.now(),
            'eventId': event_id
        }
        
        if influenced_setlist_id:
            chat_message['influencedSetlistId'] = influenced_setlist_id
        
        event_ref = db.collection('events').document(event_id)
        event_doc = event_ref.get()
        
        if not event_doc.exists:
            return {"error": "Event not found"}
        
        event_data = event_doc.to_dict()
        chat_history = event_data.get('chatHistory', [])
        chat_history.append(chat_message)
        
        event_ref.update({
            'chatHistory': chat_history,
            'updated': datetime.now()
        })
        
        return {
            "success": True,
            "message": "Chat message added",
            "chat_history_length": len(chat_history)
        }
    
    except Exception as e:
        return {"error": f"Failed to add chat message: {str(e)}"}


if __name__ == "__main__":
    mcp.run()