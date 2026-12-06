"""Names-only candidate crosswalk; not a verified execution or one-to-one UI mapping."""
import csv,re,pathlib,collections
p=pathlib.Path(__file__).parent
rules=[
(r'pricingcompset','G26'),(r'hostcalendar.*(?:blockreason|block)','G13'),(r'hostcalendar.*multicalendar','G14'),
(r'hostcalendar.*today','G24'),(r'googlecalendarconnect|calendarconnect|importedcalendar','G15'),
(r'hostcalendar|listingeditor.*availability','G11 G12'),(r'hoststats|listing_stats','G25'),
(r'listingeditor.*(?:pricing|price)|hostsettings.*pricing|setup.*pricing','G10'),
(r'listingeditor.*accessibility','G08 B09'),(r'listingeditor.*location|addressverification','G04'),
(r'listingeditor.*(?:removelisting|criticalaction)','G20'),(r'listingeditor.*(?:status|api_status)|listingvisibility|listingstatus','G19'),
(r'listingeditor.*(?:cohosting|cohost)|profiletab.*cohost','G21 G27'),
(r'listingeditor.*guestrequirements|houserules','B08 G09'),(r'listingeditor.*documents','C19'),
(r'listingverification','G28 N05'),(r'listingeditor|listingeditor.*offerings','G18'),
(r'hostreservation','G22 G23'),(r'hostreview|hostingdetails.*guestreview','B10'),
(r'recentlyviewed','A14'),(r'proactivewishlist','D08'),(r'wishlistdetails.*rename','D04'),
(r'wishlist.*(?:map|details)','D03'),(r'pick_wishlist|pickwishlist|wishlist\.nux','D02'),
(r'wishlist|wish_list','D01 D03'),(r'messaging.*inbox.*search','E06'),(r'messaging.*inbox','E01'),
(r'messaging.*(?:media_picker|mediapicker|composebar)','E03 E04'),(r'messaging.*(?:mediaviewer|gallery)','E05'),
(r'messaging.*(?:groupthread|invitation)','E10'),(r'messaging.*quickreplies','E11 E12'),
(r'messaging.*translation|autotranslate','E13'),(r'trust.*messaging','E14'),
(r'messaging.*thread|messaging.*sharecontent','E02 E10'),(r'messaging|contact_host','E02 E07'),
(r'reservationcancellation','C09'),(r'reservationalteration','C08'),(r'reservationguests','A07'),
(r'hostreservation|reservationparent|generic_reservation','C06 C07'),(r'reservations','C06 C18'),
(r'journey.*map|tripstabmap','C11'),(r'calendar_check_in|pdp_calendar','C01 C02'),
(r'calendar','C10'),(r'checkout.*(?:payment|pricing)|pricingbreakdown','C14 H02'),
(r'checkout','C13 C14 C15'),(r'guestpaymenthistory','H05'),(r'processrefund|repayment|refund','H07'),
(r'paymentsandpayouts|paymentspayouts','H04'),(r'payments|payment_sheet','H01 H02'),
(r'helpcenter.*contactus','I02'),(r'helpcenter|help_article|helparticle','I01'),
(r'aircover|reviewdispute','I05 I07'),(r'airlock|enforcement','I06 I09'),
(r'profilephotoverification|identity','F06'),(r'a11ysettings','F11'),
(r'profiletab.*loginandsecurity','F09'),(r'profiletab.*logout','F14'),
(r'profiletab.*personalinfo','F08'),(r'profile.*privacy|profilevisibility','F10'),
(r'profiletab.*language','F12'),(r'profile.*(?:photo|edit)','F05'),
(r'hostprofile','F17 B11'),(r'profiletab|profile_info|\.profile\.nav','F01'),
(r'login|sign_in|signin','F02'),(r'otp|oob_challenge|phoneverification','F04'),
(r'notification','F13 E15'),(r'splashscreen|splash_screen','K01'),
(r'photopicker|photo_picker|media_picker','G06 K07'),(r'photo_markup|photomarkup','G06'),
(r'immersivevideo|detail_photo_video','B05'),(r'detail_photo|photo_carousel|photo_marquee|photomarkupeditor','B03 B04'),
(r'listing_review|reviews\.nav','B10'),(r'document_preview','C19 E05'),
(r'pdp.*map|place_map','B13'),(r'map.*(?:search|redo)|mapplacesearch','A11'),
(r'base_map_marker|map_row_marker|map_info_window|map_card','A12'),
(r'map_view|map_toolbar|map_row','A11 A12'),(r'placesearch|listings\.autocomplete','A05'),
(r'explore.*stayssearch|searchintentactivity|search_input','A04 A05'),
(r'search_filter|search_settings','A08 A09'),(r'listing_search_result','A10'),
(r'listing_preview_card','G16'),(r'listing_card_status','G19'),
(r'homescreen|homeactivity','A01'),(r'shareactivity|share_preview|kakaoshare','D06')]
headers=[('xml-audit.csv','원본 XML 경로','XML'),('navigation-audit.csv','내비게이션 후보','NAV'),('manifest-audit.csv','클래스','ACTIVITY')]
rows=[]
for filename,col,typ in headers:
 for r in csv.DictReader((p/filename).open(encoding='utf-8-sig')):
  ident=r[col].strip('`').lower()
  # Exclude framework/SDK-only/debug names from automatic screen proposals even if keywords match.
  support=bool(re.search(r'/(?:abc_|mtrl_|design_|notification_template|material_)|^(?:androidx\.|com\.stripe\.|com\.braintreepayments\.|com\.razorpay\.)|debug|playground|codelab|tooling|prototype|demo',ident))
  matched=next(((pat,ids) for pat,ids in rules if re.search(pat,ident)),None) if not support else None
  if support: status='기술·SDK·개발 구성 검토'; ids=''; reason='명칭 기반 보조 구성 후보'
  elif matched: status='정적 기능 후보';pat,ids=matched;reason='정적 이름 패턴: '+pat
  else:status='정확한 기능 대응 보류';ids='';reason='이름만으로 화면 특정 불가'
  rows.append([typ,r['ID'],r[col],ids,status,reason,'실행 미검증'])
with (p/'reference-crosswalk-candidates.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['종류','원본 인덱스','원본 식별자','부동산 요구사항 후보','상태','정적 근거','실행 판정']);w.writerows(rows)
assert len(rows)==1313
print(collections.Counter((r[0],r[4]) for r in rows))
