// Exact Korean resource labels from output/ui_inventory.json of APK pipeline v0.3.
// These are history filters, not a verified booking-home taxonomy.
const categoryRows=[
["activities","레저/체험","0x7f140fc0"],
["attractions","여행/명소","0x7f140fc2"],
["beauty","뷰티","0x7f140fc3"],
["cafe","카페","0x7f140fc4"],
["entertainment","스포츠/오락","0x7f140fc5"],
["events","공연/전시","0x7f140fc6"],
["food","음식점","0x7f140fc7"],
["health","건강/의료","0x7f140fc8"],
["life","생활/편의","0x7f140fc9"],
["lodging","숙박","0x7f140fca"],
["nature","자연","0x7f140fcb"],
["others","기타","0x7f140fcc"],
["shopping","쇼핑/유통","0x7f140fcd"],
["space_rental","장소대여","0x7f140fce"],
["train_ticket","승차권","0x7f140fcf"]
];
export const resourceCategories=categoryRows.map(([key,label,resourceId])=>({key,label,resourceId,resource:"map_my_timeline_page_businesstype_filter_"+key,source:"APK history industry filter",bookingCategoryVerified:false}));
const filterRows=[
["atmsp","분위기","0x7f14053e"],
["bnft","혜택∙결제","0x7f14053f"],
["date","날짜/인원","0x7f140540"],
["facility","시설∙서비스","0x7f140541"],
["food","음식 종류","0x7f140542"],
["numppl_sub","인원","0x7f140544"],
["order","정렬","0x7f140545"],
["purpose","목적","0x7f140547"],
["themes","테마","0x7f140548"]
];
export const bookingFilters=filterRows.map(([key,label,resourceId])=>({key,label,resourceId,resource:"map_bkg_searchlist_filter_"+key,optionsVerified:false}));
export const reservationLabels=[
{key:"allitems",label:"전체 예약상품",resourceId:"0x7f140534"},
{key:"bkgavailable",label:"예약가능",resourceId:"0x7f140535"},
{key:"bkgclosed",label:"예약마감",resourceId:"0x7f140536"},
{key:"bkgslot_notify",label:"빈자리 알림받기",resourceId:"0x7f140537"},
{key:"otheritems",label:"다른 예약상품",resourceId:"0x7f140555"},
{key:"time",label:"시간을 선택하세요.",resourceId:"0x7f14055b"}
].map(x=>({...x,resource:"map_bkg_searchlist_"+x.key}));
export const bookingRoutes=[
["program","프로그램"],["leisure","레저"],["travel","여행"],["fine-dining","파인다이닝"],["restaurant","음식점"],["magazines","매거진"]
].map(([key,displayLabel])=>({key,displayLabel,url:"https://booking.map.naver.com/products/"+key,source:"assets/default_app_info.json",publicPageObserved:true,formVerified:false}));
export const layouts=["booking_search_result_fragment","booking_search_routing_fragment","booking_search_web_result_fragment","fragment_booking_web","fragment_hot_place_detail","fragment_hot_place_end","search_view_place_filter","search_view_place_filter_item"].map(x=>"res/layout/"+x+".xml");
export const evidenceCoverage={industryHistoryLabels:resourceCategories.length,bookingFilterLabels:bookingFilters.length,reservationLabels:reservationLabels.length,configuredProductRoutes:bookingRoutes.length,layoutNames:layouts.length,completeBookingForms:0,verifiedBookingHierarchy:0};
