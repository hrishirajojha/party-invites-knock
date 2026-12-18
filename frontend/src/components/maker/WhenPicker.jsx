import { useState } from "react";
import { DateStrip } from "@/components/maker/DateStrip";
import { TimeRuler, fromHHMM, toHHMM } from "@/components/maker/TimeRuler";

// Date and time without the browser's picker; emits "YYYY-MM-DDTHH:MM" once a day is chosen.
export const WhenPicker = ({ value, onChange, defaultTime = "19:00" }) => {
  const [day, hhmm] = value ? value.split("T") : ["", defaultTime];
  const [time, setTime] = useState(fromHHMM(hhmm));
  const emit = (d, t) => { if (d) onChange(`${d}T${toHHMM(t)}`); };
  return (
    <div className="when-pick">
      <DateStrip value={day} onChange={(d) => emit(d, time)} />
      <TimeRuler value={time} onChange={(t) => { setTime(t); emit(day, t); }} />
    </div>
  );
};
