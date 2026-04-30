import { useSimulationStore } from '../simulation/store';

export type P2PMessageType = 
  | 'CHOKE_APPROACH_NOTICE' 
  | 'ETA_EXCHANGE' 
  | 'PRIORITY_RESULT' 
  | 'YIELD_CONFIRMATION' 
  | 'DUMPER_PROCEEDING' 
  | 'SAFE_ZONE_CONFIRMED'
  | 'WAITER_PROCEEDING';

export interface P2PMessage {
  type: P2PMessageType;
  sender_id: number;
  target?: number | 'BROADCAST';
  payload: any;
}

export class P2PChannel {
  private ws: WebSocket | null = null;
  public truckId: number;
  private handlers: ((msg: P2PMessage) => void)[] = [];
  public currentNegotiationState: 'NONE' | 'NEGOTIATING' | 'WAITING' | 'DUMPING' = 'NONE';
  public targetChokePoint: { x: number, y: number } | null = null;
  public estimatedEta: number = Infinity;
  public peerId: number | null = null;

  constructor(truckId: number) {
    this.truckId = truckId;
    this.connect();
  }

  private connect() {
    this.ws = new WebSocket(`ws://localhost:8000/ws/p2p/${this.truckId}`);
    
    this.ws.onmessage = (event) => {
      try {
        const msg: P2PMessage = JSON.parse(event.data);
        if (msg.sender_id === this.truckId) return; // ignore self
        useSimulationStore.getState().addLogMessage('P2P', `RECV ${msg.type} from T${msg.sender_id}`);
        this.handlers.forEach(h => h(msg));
      } catch (e) {
        console.error('Failed to parse P2P message', e);
      }
    };
    
    this.ws.onclose = () => {
      if (this.ws) {
        setTimeout(() => this.connect(), 2000);
      }
    };
  }

  public close() {
    if (this.ws) {
      const ws = this.ws;
      this.ws = null;
      ws.close();
    }
  }

  public send(target: number | 'BROADCAST', type: P2PMessageType, payload: any = {}) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      const msg: P2PMessage = {
        sender_id: this.truckId,
        target,
        type,
        payload
      };
      useSimulationStore.getState().addLogMessage('P2P', `SEND ${type} to ${target}`);
      this.ws.send(JSON.stringify(msg));
    }
  }

  public onMessage(handler: (msg: P2PMessage) => void) {
    this.handlers.push(handler);
  }

  public initiateNegotiation(eta: number) {
    this.currentNegotiationState = 'NEGOTIATING';
    this.estimatedEta = eta;
    this.send('BROADCAST', 'CHOKE_APPROACH_NOTICE', { eta });
  }

  public handleNegotiationMessage(msg: P2PMessage) {
    if (msg.type === 'CHOKE_APPROACH_NOTICE') {
      if (this.currentNegotiationState === 'NONE') {
        this.currentNegotiationState = 'NEGOTIATING';
        // Respond with our ETA
        this.send(msg.sender_id, 'ETA_EXCHANGE', { eta: this.estimatedEta });
      }
      this.peerId = msg.sender_id;
      this.resolvePriority(msg.payload.eta);
    } else if (msg.type === 'ETA_EXCHANGE') {
      this.peerId = msg.sender_id;
      this.resolvePriority(msg.payload.eta);
    } else if (msg.type === 'PRIORITY_RESULT') {
      if (msg.payload.role === 'DUMPER') {
        this.currentNegotiationState = 'WAITING';
        this.send(msg.sender_id, 'YIELD_CONFIRMATION');
      }
    } else if (msg.type === 'SAFE_ZONE_CONFIRMED') {
      if (this.currentNegotiationState === 'WAITING') {
        this.currentNegotiationState = 'NONE';
        this.peerId = null;
        this.send(msg.sender_id, 'WAITER_PROCEEDING');
      }
    }
  }

  private resolvePriority(peerEta: number) {
    if (this.estimatedEta < peerEta || (this.estimatedEta === peerEta && this.truckId < (this.peerId || Infinity))) {
      // I am faster
      this.currentNegotiationState = 'DUMPING';
      this.send(this.peerId || 'BROADCAST', 'PRIORITY_RESULT', { role: 'WAITER' });
    } else {
      // I am slower
      this.currentNegotiationState = 'WAITING';
      this.send(this.peerId || 'BROADCAST', 'PRIORITY_RESULT', { role: 'DUMPER' });
    }
  }
}
