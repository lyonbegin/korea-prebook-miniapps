// Synthetic adapter input. No captured provider records or live availability.
export const fixture={mode:"fixture",
 shortcutLayout:{rows:[{items:[{key:"food",label:"음식점"},{key:"hotel",label:"숙박"},{key:"beauty",label:"미용"},{key:"medical",label:"병원"}]}]},
 shortcutGroup:{groups:[{label:"생활 서비스 (예시)",items:[{key:"food",label:"음식점"},{key:"hotel",label:"숙박"},{key:"beauty",label:"미용"},{key:"medical",label:"병원"},{key:"leisure",label:"레저·체험"}]}]},
 componentLayout:{components:[{key:"recommended",label:"추천 서비스 (예시)",template:"CAROUSEL",categoryChips:[{key:"all",label:"전체",isSelected:true}]}]},
 components:[{metadata:{key:"recommended"},items:[{id:"demo1",label:"예시 식당",placeInfo:{placeId:"demo1",name:"예시 식당",address:"예시 주소"}},{id:"demo2",label:"예시 숙박 상품",commercialTravelInfo:{productId:"demo2",price:100000}},{id:"demo3",label:"예시 체험상품",bizItemInfo:{bizItemId:"demo3",businessId:"demo-business"}}]}],
 places:[{id:"demo1",name:"예시 식당",category:"음식점",address:"예시 주소",popularMenus:[{name:"예시 메뉴",price:12000}],realTimeBookingInfo:{itemId:"demo-item",itemName:"예시 식사 예약",timeSlots:[{date:"2026-12-01",time:"12:00",available:true},{date:"2026-12-01",time:"12:30",available:false},{date:"2026-12-01",time:"18:00",available:true}],reservationPeopleNumber:{min:1,max:4}}},{id:"demo2",name:"예시 숙소",category:"숙박",address:"예시 주소"},{id:"demo3",name:"예시 미용실",category:"미용",address:"예시 주소"},{id:"demo4",name:"예시 병원",category:"병원",address:"예시 주소"}],
 searchShortcuts:{items:[{key:"food",label:"음식점"}]},filterShortcuts:{items:[{id:"f1",label:"필터 예시"}]}
};
