import { handoff } from "./xconnect.js";

const result = handoff(location.search);
history.replaceState({}, "", result.path);
const channel = new BroadcastChannel("ab-x-connect");
channel.postMessage(result.message);
document.documentElement.textContent = result.sentence;
