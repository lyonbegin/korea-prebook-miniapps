import React from "react";
import {ChevronRight} from "lucide-react";

export function RiverAvatar({size=54}){
  return <svg className="river-avatar" width={size} height={size} viewBox="0 0 64 64" fill="none" aria-hidden="true">
    <path d="M19 19.5C22.5 12.5 40.8 11.8 45 19.2" stroke="#b83b19" strokeWidth="3" strokeLinecap="round"/>
    <path d="M32 12V7.5" stroke="#b83b19" strokeWidth="3" strokeLinecap="round"/>
    <path d="M34.5 5.5L36 3.5L37.5 5.5L39.5 7L37.5 8.5L36 10.5L34.5 8.5L32.5 7L34.5 5.5Z" fill="#ffb18f"/>
    <rect x="8" y="17" width="48" height="40" rx="19" fill="#fa5a33"/>
    <path d="M8.5 37H5.8C3.8 37 3 35.4 3 33.5V29.5C3 27.5 4 26 6 26H8.5M55.5 37H58.2C60.2 37 61 35.4 61 33.5V29.5C61 27.5 60 26 58 26H55.5" stroke="#b83b19" strokeWidth="2.5" strokeLinecap="round"/>
    <rect x="14" y="23" width="36" height="25" rx="12.5" fill="#fff8f3"/>
    <path d="M21 32.5V33M29 32.5V33M37 32.5V33M45 32.5V33" stroke="#313944" strokeWidth="3" strokeLinecap="round"/>
    <path d="M27 39C30 42 34.5 42 37.5 39" stroke="#d64a26" strokeWidth="2.3" strokeLinecap="round"/>
    <path d="M18 51.5C23 56 42 56 47 51.5" stroke="#ff9676" strokeWidth="2" strokeLinecap="round"/>
  </svg>;
}

export default function RiverConcierge({onClick,className="",compact=false}){
  return <div className={"river-concierge "+(compact?"river-compact ":"")+className}>
    <button type="button" onClick={onClick} aria-label="리버와 상담·예약 진행">
      <RiverAvatar size={compact?44:54}/>
      <span className="river-copy"><small>HITEL RIVER</small><b>상담부터 예약까지 리버에게 맡겨보세요</b><em>현재 서비스 정보를 이어서 안내해 드릴게요</em></span>
      <ChevronRight size={21}/>
    </button>
  </div>;
}
