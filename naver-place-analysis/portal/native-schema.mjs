// Source: DEX enum initializer literals from NAVER Maps 6.13.1.2.
// APK SHA256: 4985a3914c54f11133c3ee29ce1f6cd8d10e5be49d0733439e601430dd4d0637.
// These are static model definitions, not live service coverage.
export const nativeTemplates=Object.freeze("CAROUSEL_POI CAROUSEL_BIZITEM CAROUSEL_BIZITEM_POSTER CAROUSEL_TRAVELITEM CAROUSEL_CUSTOM TWOCOL_POI TWOCOL_BIZITEM TWOCOL_CUSTOM BIG_SHORTCUT_POI BIG_SHORTCUT_BIZITEM BIG_SHORTCUT_CUSTOM GALLERY_POI GALLERY_BIZITEM GALLERY_CUSTOM HERO_POI HERO_BIZITEM HERO_CUSTOM LIST_POI LIST_BIZITEM CIRCLE_POI CIRCLE_BIZITEM CIRCLE_CUSTOM RANKLIST_POI RANKLIST_BIZITEM NUDGE_BANNER".split(" "));
export const layoutKinds=Object.freeze("TWO_COL CAROUSEL BIG_SHORTCUT GALLERY HERO LIST CIRCLE RANKLIST NUDGE_BANNER".split(" "));
export const sourceKinds=Object.freeze(["POI","BIZ_ITEM","TRAVEL","CUSTOM"]);
export const bizItemTypes=Object.freeze(["STANDARD","DELIVERY","PICKUP","VISIT","DRIVETHRU","DELIVERY_ROBOT"]);
export const historyKinds=Object.freeze(["RESERVATION","HOTEL","TRAIN_TICKET","FLIGHT_TICKET"]);
export const calendarDayTypes=Object.freeze(["DIM","TODAY","DEFAULT","HOLIDAY","HOLIDAY_SELECTED"]);
export const filterKinds=Object.freeze(["SORT","BENEFIT_PAYMENT","FOOD_TYPE","PURPOSE","THEME","ATMOSPHERE","FACILITY"]);
export const originalFilterKeys=Object.freeze("SortingOrder FilterTakeout FilterBookingPromotion FilterCoupon FilterNpay FilterOpening FilterWheelchairEntrance CidList VotingMenu Menu Voting OptionOrSearch ContextQuery".split(" "));
export const additionalInfoTypes=Object.freeze(["COUPON","NPAY","NPAY_PLUS","PERIOD","PRICE","TIME"]);
export const sourceClasses={
 templates:"classes6.dex:com.naver.map.core.booking.domain.model.TemplateType",
 layouts:"classes6.dex:com.naver.map.core.booking.domain.model.LayoutKind",
 sources:"classes6.dex:com.naver.map.core.booking.domain.model.SourceKind",
 bizItem:"classes3.dex:com.naver.map.base.codegen.porta.type.BizItemType",
 history:"classes27.dex:com.naver.map.feature.my.home.ui.section.history.HistoryBookingKind",
 calendar:"classes30.dex:com.naver.map.feature.search.booking.result.modal.CalendarDayType",
 filter:"classes30.dex:com.naver.map.feature.search.booking.result.model.FilterCategory",
 originalFilter:"classes30.dex:com.naver.map.feature.search.booking.result.model.OriginalCategory"
};
export function resolveTemplate(template){
 if(!nativeTemplates.includes(template))return {kind:"FALLBACK",source:null,verifiedStatic:false};
 const kind=template==="NUDGE_BANNER"?"NUDGE_BANNER":template.startsWith("TWOCOL_")?"TWO_COL":layoutKinds.find(k=>template.startsWith(k+"_"));
 const source=template.includes("BIZITEM")?"BIZ_ITEM":template.endsWith("_POI")?"POI":template.endsWith("_TRAVELITEM")?"TRAVEL":template.endsWith("_CUSTOM")?"CUSTOM":null;
 return {kind,source,verifiedStatic:true};
}
// The common controls are based on placeList selection; type-to-form mapping is not known.
// Never infer that all six product types require a date/time/person form.
export const bookingContract={source:"classes30.dex RealtimeBooking + placeList GraphQL",fields:[{key:"itemId",label:"예약상품",type:"product"},{key:"timeSlots",label:"예약 날짜 및 시간",type:"available_slot"},{key:"reservationPeopleNumber",label:"인원",type:"bounded_integer"},{key:"bookingUrl",label:"예약 연결",type:"external_handoff"}],typeToFormVerified:false,completeFormVerified:false,submitEnabled:false};
export const staticCoverage={classCandidates:1953,enumClasses:36,queryDefinitions:13,layoutKinds:9,templateKinds:25,productTypes:6,historyKinds:4,filterKinds:7,originalFilterKeys:13,liveProviderVerified:false};
