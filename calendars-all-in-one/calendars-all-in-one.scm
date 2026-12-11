; 2026/12/07 > calendar-gimp3.scm adapted for GIMP 3 by PixLab (Patrice Laborda)
;
; GIMP 3.2.8 compatibility port (originally written for GIMP 2.10).
;
; - Updated deprecated GIMP PDB procedure names to their GIMP 3 equivalents.
; - Updated layer, drawable, image, text, font and selection API calls.
; - Adapted active-layer and layer-list handling to GIMP 3 return values.
; - Updated font handling and text rendering for GIMP 3.
; - Replaced obsolete constants and unsupported Scheme functions.
; - Removed obsolete progress-update calls.
; - Added optional "Add the Month Year on top" checkbox in Month mode.
; - Added optional "Add the year on the top" checkbox in Year mode.
; - Added configurable year and month headings using the selected text font.
; - Improved heading sizing, positioning and spacing to prevent overlap.
; - Reworked Year layout to prevent month grids from overlapping.
; - Updated Year mode to render directly into the original image.
; - Preserved the user's selection and restored it after rendering.
; - Updated the script installation path for GIMP 3.
; - Preserved the original calendar options and Month mode functionality.
; - Added "Start month" and "End month" in Year mode. If the end month is
;   before the start month, the calendar continues into the next year.
; - Fixed division by zero in Year mode with a single row or column.
; - Fixed "floating selection belongs to a layer mask or channel" error when
;   a channel or layer mask is active instead of a layer.
;
; 2026/12/08 > Added features and fixes
;
; New in Calendar Year:
; - "Start month:" and "End month:" options, to generate only some months.
; - Ranges can cross into the next year (e.g. November to April).
;   "Year" is then the year of the start month.
; - The year heading shows both years in that case (e.g. "2027 - 2028").
; - The grid adapts to the number of months selected.
; - A single column is centered horizontally.
; - "End month:" lists December first, so the default is still a full year.
;
; Fixes:
; - Calendar Year: no more division by zero with a single row or column,
;   so 12 columns can now be used.
; - Calendar Month and Year: no more "floating selection belongs to a layer
;   mask or channel" error. If a mask or channel is active, the script uses
;   the mask's layer, the selected layer, or else the bottom layer.

;==================================================
; sg-calendar-from-210.scm
; Last modification by PixLab
; Added Translation: Ukrainian (PixLab) also added translation of Serbian Latin & Cyrillic (Skynet), Croatian (Skynet), Slovenian (Skynet), Macedonian (Skynet), Swedish (Ullis), Russian (Leonid), Catalan (Xavier)
; Increase Years up to 2099 all tested 1 by 1
; Change all labels to be a lot more descriptive
; Change default values, added sliders, fixed a bug in "Date position"
; 2023/10/06 -> on GIMP 2.10.34 > http://gimpchat.com/viewtopic.php?f=9&t=20565&start=0
;==================================================
; 210_calendar.scm
; last modified/tested by Paul Sherman [gimphelp.org]
; 05/11/2019 on GIMP 2.10.10
;==================================================
;
; Installation:
; This script should be placed in the user or system-wide script folder.
;
; GIMP 3.2.8 user script folders:
;   Windows: %APPDATA%\\GIMP\\3.0\\scripts
;   Linux:   ~/.config/GIMP/3.0/scripts
;   macOS:   ~/Library/Application Support/GIMP/3.0/scripts
;
; The legacy GIMP 2.10 paths below are retained as historical notes.
;
;	Windows 7/10
;	C:\Program Files\GIMP 2\share\gimp\2.0\scripts
;	or
;	C:\Users\YOUR-NAME\AppData\Roaming\GIMP\2.10\scripts
;	
;    
;	Linux
;	/home/yourname/.config/GIMP/2.10/scripts  
;	or
;	Linux system-wide
;	/usr/share/gimp/2.0/scripts
;
;==================================================
;
; LICENSE
;
;    This program is free software: you can redistribute it and/or modify
;    it under the terms of the GNU General Public License as published by
;    the Free Software Foundation, either version 3 of the License, or
;    (at your option) any later version.
;
;    This program is distributed in the hope that it will be useful,
;    but WITHOUT ANY WARRANTY; without even the implied warranty of
;    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
;    GNU General Public License for more details.
;
;    You should have received a copy of the GNU General Public License
;    along with this program.  If not, see <http://www.gnu.org/licenses/>.
;
;==============================================================
; Original information 

; Revision: January 2012 - added Hungarian translation (thanks to petrikp)
;           March 2012   - added Polish (thanks to Mario)
; 'layout'
;   0 = Allow week 6
;   1 = Force week 6
;   2 = Wrap w6 to w1
;   3 = Wrap w6 to w5
;==============================================================


(define (sg-calendar-rect-select image x y width height)
  (gimp-context-push)
  (gimp-context-set-feather FALSE)
  (gimp-image-select-rectangle image CHANNEL-OP-REPLACE x y width height)
  (gimp-context-pop)
)

(define (sg-calendar-load-selection image channel)
  (gimp-context-push)
  (gimp-context-set-antialias FALSE)
  (gimp-context-set-feather FALSE)
  (gimp-image-select-item image CHANNEL-OP-REPLACE channel)
  (gimp-context-pop)
)


;; The calendar can only be built on a layer. If a layer mask or a channel is
;; active, use the layer owning the mask, else the selected layer, else the
;; bottom layer of the image.
(define (sg-calendar-pick-layer image drawable)
  (cond
    ((= (car (gimp-item-id-is-layer drawable)) TRUE) drawable)
    ((= (car (gimp-item-id-is-layer-mask drawable)) TRUE)
     (car (gimp-layer-from-mask drawable)))
    (else
     (let ((selected (vector->list (car (gimp-image-get-selected-layers image))))
           (all (vector->list (car (gimp-image-get-layers image)))))
       (if (pair? selected)
           (car selected)
           (car (reverse all)))))))

(define sg-calendar-languages '("English" "Deutsch" "Italiano" "Español" "Français" "Magyar" "Polski" "Українська"
                                "Srpski (latinica)" "Српски (ћирилица)" "Hrvatski" "Slovenščina"
                                "Македонски" "Svenska" "Русский" "Català"
                                "Português" "Nederlands" "日本語" "繁體中文（台灣）"))

(define sg-calendar-months '(
                  ; English
                              ("January"      "February"     "March"       "April"
                               "May"          "June"         "July"        "August"
                               "September"    "October"      "November"    "December")
                  ; German
                              ("Januar"       "Februar"      "März"        "April"
                               "Mai"          "Juni"         "Juli"        "August"
                               "September"    "Oktober"      "November"    "Dezember")
                  ; Italian
                              ("Gennaio"      "Febbraio"     "Marzo"       "Aprile"
                               "Maggio"       "Giugno"       "Luglio"      "Agosto"
                               "Settembre"    "Ottobre"      "Novembre"    "Dicembre")
                  ; Spanish
                              ("Enero"        "Febrero"      "Marzo"       "Abril"
                               "Mayo"         "Junio"        "Julio"       "Agosto"
                               "Septiembre"   "Octubre"      "Noviembre"   "Diciembre")
                  ; French
                              ("Janvier"      "Février"      "Mars"        "Avril"
                               "Mai"          "Juin"         "Juillet"     "Août"
                               "Septembre"    "Octobre"      "Novembre"    "Décembre")
                  ; Hungarian
                              ("Január"       "Február"      "Március"     "Április"
                               "Május"        "Június"       "Július"      "Augusztus"
                               "Szeptember"   "Október"      "November"    "December")
                  ; Polish
                              ("Styczeń"      "Luty"         "Marzec"      "Kwiecień"
                               "Maj"          "Czerwiec"     "Lipiec"      "Sierpień"
                               "Wrzesień"     "Październik"  "Listopad"    "Grudzień")
                  ; Ukrainian
                              ("Січень"       "Лютий"        "Березень"    "Квітень"
                               "Травень"      "Червень"      "Липень"      "Серпень"
                               "Вересень"     "Жовтень"      "Листопад"    "Грудень")
                  ; Serbian Latin
                              ("Januar"       "Februar"      "Mart"        "April"
                               "Maj"          "Jun"          "Jul"         "Avgust"
                               "Septembar"    "Oktobar"      "Novembar"    "Decembar")
                  ; Serbian Cyrillic
                              ("Јануар"       "Фебруар"     "Март"        "Април"
                               "Мај"          "Јун"         "Јул"         "Август"
                               "Септембар"    "Октобар"     "Новембар"    "Децембар")
                  ; Croatian
                              ("Siječanj"     "Veljača"      "Ožujak"      "Travanj"
                               "Svibanj"      "Lipanj"       "Srpanj"      "Kolovoz"
                               "Rujan"        "Listopad"     "Studeni"     "Prosinac")
                  ; Slovenian
                              ("Januar"       "Februar"      "Marec"       "April"
                               "Maj"          "Junij"        "Julij"       "Avgust"
                               "September"    "Oktober"      "November"    "December")
                  ; Macedonian
                              ("Коложег"      "Сечко"        "Цутар"       "Тревен"
                               "Косар"        "Жетвар"       "Златец"      "Житар"
                               "Гроздобер"    "Листопад"     "Студен"      "Снежник")
                  ; Swedish
                              ("Januari"      "Februari"     "Mars"        "April"
                               "Maj"          "Juni"         "Juli"        "Augusti"
                               "September"    "Oktober"      "November"    "December")
                  ; Russian
                              ("Январь"       "Февраль"      "Март"        "Апрель"
                               "Май"          "Июнь"         "Июль"        "Август"
                               "Сентябрь"     "Октябрь"      "Ноябрь"      "Декабрь")
                  ; Catalan
                              ("Gener"        "Febrer"       "Març"        "Abril"
                               "Maig"         "Juny"         "Juliol"      "Agost"
                               "Setembre"     "Octubre"      "Novembre"    "Desembre")
                  ; Portuguese
                              ("Janeiro"      "Fevereiro"    "Março"       "Abril"
                               "Maio"         "Junho"        "Julho"       "Agosto"
                               "Setembro"     "Outubro"      "Novembro"    "Dezembro")
                  ; Dutch
                              ("Januari"      "Februari"     "Maart"       "April"
                               "Mei"          "Juni"         "Juli"        "Augustus"
                               "September"    "Oktober"      "November"    "December")
                  ; Japanese
                              ("1月"          "2月"          "3月"         "4月"
                               "5月"          "6月"          "7月"         "8月"
                               "9月"          "10月"         "11月"        "12月")
                  ; Traditional Chinese (Taiwan)
                              ("一月"         "二月"         "三月"        "四月"
                               "五月"         "六月"         "七月"        "八月"
                               "九月"         "十月"         "十一月"      "十二月")
                              ))

(define sg-calendar-weekdays '(
                  ; English
                                ("Monday"       "Tuesday"     "Wednesday"   "Thursday"
                                 "Friday"       "Saturday"    "Sunday")
                  ; German
                                ("Montag"       "Dienstag"    "Mittwoch"    "Donnerstag"
                                 "Freitag"      "Samstag"     "Sonntag")
                  ; Italian
                                ("Lunedì"       "Martedì"     "Mercoledì"   "Giovedì"
                                 "Venerdì"      "Sabato"      "Domenica")
                  ; Spanish
                                ("Lunes"        "Martes"      "Miércoles"   "Jueves"
                                 "Viernes"      "Sábado"      "Domingo")
                  ; French
                                ("Lundi"        "Mardi"       "Mercredi"    "Jeudi"
                                 "Vendredi"     "Samedi"      "Dimanche")
                  ; Hungarian
                                ("hétfő"        "kedd"        "szerda"      "csütörtök"
                                 "péntek"       "szombat"     "vasárnap")
                  ; Polish
                                ("Poniedziałek" "Wtorek"      "Środa"       "Czwartek"
                                 "Piątek"       "Sobota"      "Niedziela")
                  ; Ukrainian
                                ("Понеділок"    "Вівторок"    "Середа"      "Четвер"
                                 "П'ятниця"     "Субота"      "Неділя")
                  ; Serbian Latin
                                ("Ponedeljak"   "Utorak"      "Sreda"       "Četvrtak"
                                 "Petak"        "Subota"      "Nedelja")
                  ; Serbian Cyrillic
                                ("Понедељак"    "Уторак"      "Среда"       "Четвртак"
                                 "Петак"        "Субота"      "Недеља")
                  ; Croatian
                                ("Ponedjeljak"  "Utorak"      "Srijeda"     "Četvrtak"
                                 "Petak"        "Subota"      "Nedjelja")
                  ; Slovenian
                                ("Ponedeljek"   "Torek"       "Sreda"       "Četrtek"
                                 "Petek"        "Sobota"      "Nedelja")
                  ; Macedonian
                                ("Понеделник"   "Вторник"     "Среда"       "Четврток"
                                 "Петок"        "Сабота"      "Недела")
                  ; Swedish
                                ("Måndag"       "Tisdag"      "Onsdag"      "Torsdag"
                                 "Fredag"       "Lördag"      "Söndag")
                  ; Russian
                                ("Понедельник"  "Вторник"     "Среда"       "Четверг"
                                 "Пятница"      "Суббота"     "Воскресенье")
                  ; Catalan
                                ("Dilluns"      "Dimarts"     "Dimecres"    "Dijous"
                                 "Divendres"    "Dissabte"    "Diumenge")
                  ; Portuguese
                                ("Segunda-feira" "Terça-feira" "Quarta-feira" "Quinta-feira"
                                 "Sexta-feira"   "Sábado"      "Domingo")
                  ; Dutch
                                ("Maandag"      "Dinsdag"     "Woensdag"    "Donderdag"
                                 "Vrijdag"      "Zaterdag"    "Zondag")
                  ; Japanese
                                ("月曜日"       "火曜日"      "水曜日"      "木曜日"
                                 "金曜日"       "土曜日"      "日曜日")
                  ; Traditional Chinese (Taiwan)
                                ("星期一"       "星期二"      "星期三"      "星期四"
                                 "星期五"       "星期六"      "星期日")
                                ))

;; Perform a crude search for the largest font that will fit within
;; the cell (this algorithm could be better!)
;
(define (sg-calendar-calc-fontsize text font fontsize% width height)
  (let* ((fontsize 6) ;; minimum possible fontsize
         (extents '())
         (last-extents '())
         (last-fontsize 3)
         (adjust 2) )
    (set! extents (gimp-text-get-extents-font text fontsize font))
    (set! width (* width fontsize% 0.01))
    (set! height (* height fontsize% 0.01))
    (while (and (not (= last-fontsize fontsize)) (not (equal? extents last-extents)))
      (if (or (> (car extents) width) (> (cadr extents) height))
        (begin 
          (set! fontsize last-fontsize)
          (set! adjust (+ (* (- adjust 1) 0.5) 1)) )
        (begin
          (set! last-extents extents)
          (set! last-fontsize fontsize) ) )
      (set! fontsize (truncate (* fontsize adjust)))
      (set! extents (gimp-text-get-extents-font text fontsize font)) )
    (max fontsize 6) ) )
  

(define (210-calendar-month-internal image drawable lang month year sunday? letters-in-day layout text-font number-font fontsize% justify? border border-color gravity show-title?)
  ;; 'leap-year' returns one if given year is a leap year, else zero
  ;
  (define (leap-year yy) 
    (if (= (modulo yy 4) 0)
      (if  (or (> (modulo yy 100) 0) (= (modulo yy 400) 0))
        1
        0 )
      0 ) )

  ;; Given a Gregorian date, the following computes the number of days that have elapsed since
  ;; March 1st, 0000. This date is chosen as an absolute reference
  ;; so that leap days occur at the "end of the year" (simplifying 
  ;; calculations). For lack of a better name, I shall call this a
  ;; "martius date" after the Roman word for the month of March.
  ;
  (define (gregorian->martius yy mm dd)
    (set! mm (modulo (+ mm 9) 12))
    (set! yy (- yy (truncate (/ mm 10))))
    (inexact->exact (+ (truncate (* 365 yy)) 
                       (truncate (/ yy 4)) 
                       (- (truncate (/ yy 100))) 
                       (truncate (/ yy 400)) 
                       (round (* mm 30.6)) dd -1 )) )

  ;; Given a Gregorian date, return the day of the week (0=Sunday, 1=Monday,...)
  ;
  (define (day-of-week yy mm dd)
    (modulo (+ (gregorian->martius yy mm dd) 3) 7) )

  ;; The following converts from an absolute number of days since 
  ;; March 1st, 0000 (i.e., a "martius date") to a Gregorian date
  ;; A list is returned containing '(year month day)
  ;
  (define (martius->gregorian mdays)
    (let* ((yy 0)
           (mm 0)
           (mi 0)
           (dd 0) )
      (set! yy (truncate (+ (/ mdays 365.2425) (/ 1.4780 365.2425))))
      (set! dd (- mdays (truncate (* yy 365.2425))))
      (when (< dd 0)
        (set! yy (- yy 1))
        (set! dd (- mdays (truncate (* yy 365.2425)))) )
      (set! mi (inexact->exact (truncate (/ (+ 0.52 dd) 30.60))))
      (set! mm (+ (modulo (+ mi 2) 12) 1))
      (set! yy (+ yy (truncate (/ (+ mi 2) 12))))
      (set! dd (+ (- dd (round (* mi 30.6))) 1))
      (list yy mm dd) ) )

  ;; Create a list of floats evenly distributed between start and end
  ;
  (define (algebraic-prog start end elements)
    (let ((elements (inexact->exact elements))
          (incr (if (zero? start)
                  (/ end (- elements 1))
                  (/ (- (/ end start) 1) (- elements 1)) ) ) )
      (let 
        loop ((cnt (- elements 1))
              (lis (if (zero? start)
                     '(0)
                     '(1) ) ) )
        (if (zero? cnt)
          (if (zero? start)
            (reverse lis)
            (map * (reverse lis) (make-list elements start)) )
          (loop (- cnt 1) (cons (+ (car lis) incr) lis)) ) ) ) )

  ;; Create a frame layer for a cell
  ;
  (define (create-cell-frame x y w h)
    (let* ((frame-layer (car (gimp-layer-new image
                                             "Cell #1" w h
                                             RGBA-IMAGE
                                             100 LAYER-MODE-NORMAL-LEGACY ))) )
      (gimp-drawable-fill frame-layer FILL-TRANSPARENT)
      (gimp-image-insert-layer image frame-layer 0 0)
      (gimp-layer-set-offsets frame-layer x y)
      (sg-calendar-rect-select image (+ x border) (+ y border) (- w (* 2 border)) (- h (* 2 border)))
      (gimp-selection-invert image)
      (gimp-context-set-background border-color)
      (gimp-drawable-edit-fill frame-layer FILL-BACKGROUND)
      (gimp-selection-none image)
      frame-layer ) )
  
  ;; Create the text layer for a cell-frame
  ;
  (define (create-cell-text text font fontsize gravity frame-layer)
    (let* ((text-layer (car (gimp-text-font image -1 
                                                0 0 
                                                text (* 2 border) 
                                                TRUE fontsize 
                                                 font )))
           (x-align 0)
           (y-align 0) )
      (if (or (= gravity 0) (= gravity 1) (= gravity 2))
        (set! y-align -1)
        (when (or (= gravity 6) (= gravity 7) (= gravity 8))
          (set! y-align 1) ) )
      (if (or (= gravity 0) (= gravity 3) (= gravity 6))
        (set! x-align -1)
        (when (or (= gravity 2) (= gravity 5) (= gravity 8))
          (set! x-align 1) ) )
      (fu-align-layers frame-layer text-layer x-align y-align)
      text-layer
      )
    )

  ;; align layer(s) with a base-layer (layers can be either a single layer or a list of layers)
  ;; vert-align and horiz-align
  ;;  -1 = LEFT, 0 = CENTER, 1 = RIGHT
  ;
  (define (fu-align-layers base-layer layers vert-align horiz-align)
    (let* ((anchor-x (car (gimp-drawable-get-offsets base-layer)))
           (anchor-y (cadr (gimp-drawable-get-offsets base-layer)))
           (width (car (gimp-drawable-get-width base-layer)))
           (height (car (gimp-drawable-get-height base-layer))) )
      (unless (pair? layers)
        (set! layers (list layers)) )
      (if (>= vert-align 0)
        (if (= vert-align 0)
          (set! anchor-x (+ anchor-x (/ width 2)))
          (set! anchor-x (+ anchor-x width)) ) )
      (if (>= horiz-align 0)
        (if (= horiz-align 0)
          (set! anchor-y (+ anchor-y (/ height 2)))
          (set! anchor-y (+ anchor-y height)) ) )
      (while (pair? layers)
        (let* (
            (layer (car layers))
            (ref-x (car (gimp-drawable-get-offsets layer)))
            (ref-y (cadr (gimp-drawable-get-offsets layer)))
            (orig-x ref-x)
            (orig-y ref-y)
            (offset-x 0)
            (offset-y 0)
            )
          (set! width (car (gimp-drawable-get-width layer)))
          (set! height (car (gimp-drawable-get-height layer)))
          (if (>= vert-align 0)
            (if (= vert-align 0)
              (set! ref-x (+ ref-x (/ width 2)))
              (set! ref-x (+ ref-x width))
              )
            )
          (if (>= horiz-align 0)
            (if (= horiz-align 0)
              (set! ref-y (+ ref-y (/ height 2)))
              (set! ref-y (+ ref-y height))
              )
            )
          (set! offset-x (+ orig-x (- anchor-x ref-x)))
          (set! offset-y (+ orig-y (- anchor-y ref-y)))
          (gimp-layer-set-offsets layer offset-x offset-y)
          )
        (set! layers (cdr layers))
        )
      )
    )
  ;; return a list of visible layers
  ;
  (define (fu-get-visible-layers image)
    (let loop ((layers (vector->list (car (gimp-image-get-layers image))))
               (viewables '()) )
      (if (null? layers)
        (if (null? viewables)
          '()
          (reverse viewables) )
        (loop (cdr layers)
              (if (zero? (car (gimp-item-get-visible (car layers))))
                viewables
                (cons (car layers) viewables) ) ) ) ) )
        
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; Main definition starts here ;; 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
  (let* ((bg-layer 0)
         (x1 0)
         (x2 0)
         (y1 0)
         (y2 0)
         (X's '())
         (Y's '()) 
         (x's '())
         (y's '())
         (row 0)
         (total-rows 6)
         (col 0)
         (text-fontsize 6)
         (number-fontsize 6)
         (firstday (day-of-week year (+ month 1) 1))
         (days-in-month (vector 31 (+ 28 (leap-year year)) 31 30 31 30 31 31 30 31 30 31))
         (i 0)
         (frames '())
         (frame-layer 0)
         (cal-days '())
         (dates-layer 0)
         (title-layer 0)
         (title-band 0)
         (title-fontsize 6)
         (title-extents '())
         (visibles '())
         (buffer "")
         (layers '())
         (orig-bg (car (gimp-context-get-background)))
         (orig-sel 0)
         (months (list->vector (list-ref sg-calendar-months lang)))
         (title-string (string-append (vector-ref months month) " " (number->string year)))
         (weekday-strings (list->vector (map (lambda (x) 
                                               (substring x 
                                                          0 
                                                          (min (+ letters-in-day 1)
                                                               (string-length x) ) ) )
                                             (list-ref sg-calendar-weekdays lang) )))
         )         
    (gimp-context-push)
    (gimp-image-undo-group-start image)
	
	
    (if (not (= RGB (car (gimp-image-get-base-type image))))
			 (gimp-image-convert-rgb image))	
	
	
	
    (set! orig-sel (car (gimp-selection-save image)))
    (set! buffer (car (gimp-edit-named-copy (vector drawable) "buffer")))
    (set! bg-layer (car (gimp-edit-named-paste drawable buffer FALSE)))
    (gimp-floating-sel-to-layer bg-layer)
    (gimp-buffer-delete buffer)


    (set! x1 (+ border (car (gimp-drawable-get-offsets bg-layer))))
    (set! x2 (- (+ x1 (car (gimp-drawable-get-width bg-layer))) (* 2 border)))
    (set! y1 (+ border (cadr (gimp-drawable-get-offsets bg-layer))))
    (set! y2 (- (+ y1 (car (gimp-drawable-get-height bg-layer))) (* 2 border)))
    (set! X's (map round (algebraic-prog x1 x2 8)))
    (set! Y's (map round (algebraic-prog y1 y2 7))) ;; 1 row for header + five rows for weeks 
    (set! x's X's)
    (set! y's Y's)
    (set! visibles (fu-get-visible-layers image))
    (set! months (list->vector (list-ref sg-calendar-months lang)))
    (set! weekday-strings (list->vector (map (lambda (x) 
                                               (substring x 
                                                          0 
                                                          (min (+ letters-in-day 1)
                                                               (string-length x) ) ) )
                                             (list-ref sg-calendar-weekdays lang) )))
    (unless (= sunday? TRUE)
       (set! firstday (modulo (- firstday 1) 7))
      )
    (when (or (= layout 1) (and (= layout 0) (> (+ firstday (vector-ref days-in-month month)) 35)))
      (set! Y's (map round (algebraic-prog y1 y2 8))) ;; 1 row for header + six rows for weeks 
      (set! y's Y's)
      (set! total-rows 7)
      )
    (when (= show-title? TRUE)
      ;; Reserve a band above the weekday row for the month/year heading.
      (set! title-band (max 1 (round (* (/ (- y2 y1) total-rows) 0.85))))
      (set! title-fontsize (sg-calendar-calc-fontsize title-string text-font 80
                                                       (- x2 x1) (* title-band 0.8)))
      (set! title-extents (gimp-text-get-extents-font title-string title-fontsize text-font))
      (set! Y's (map round (algebraic-prog (+ y1 title-band) y2 (+ total-rows 1))))
      (set! y's Y's)
      )
    ;; Add header row with day labels
    ;; Determine fontsize for days
    (set! text-fontsize (apply min (map (lambda (text)
                               (sg-calendar-calc-fontsize text 
                                              text-font 
                                              80 
                                              (- (cadr X's) (car X's) (* 2 border)) 
                                              (- (cadr Y's) (car Y's) (* 2 border)) ) )
                             (vector->list weekday-strings) ) ) )
    (set! x's X's)
    (while (< i 7)
      (set! frames (cons (create-cell-frame (car x's) ; cell upper-left x
                                             (car y's) ; cell upper-left y
                                             (round (- (cadr x's) (car x's))) ; width
                                             (round (- (cadr y's) (car y's)))) ; height
                                             frames))
      (set! cal-days (cons (create-cell-text (vector-ref weekday-strings (modulo (- i sunday? ) 7))
                                             text-font
                                             text-fontsize 
                                             7 ;; center text in cell
                                             (car frames)) 
                                             cal-days ))
      (set! i (+ i 1))
      (set! x's (cdr x's))
      )
    (set! row (+ row 1))
    (set! y's (cdr y's))
    (set! x's X's)
    (set! i 0)

    ;; Determine fontsize for numbers
    (if (< fontsize% 80)
      (set! number-fontsize (sg-calendar-calc-fontsize "30" number-font fontsize% (- (cadr X's) (car X's) (* 4 border))  (- (cadr Y's) (car Y's) (* 4 border))))
      (set! number-fontsize (sg-calendar-calc-fontsize "30" number-font fontsize% (- (cadr X's) (car X's) (* 2 border))  (- (cadr Y's) (car Y's) (* 2 border))))
      )
    ;; create grid of "cells"
    ;; grid contains cells for the days
    ;; Each cell has a transparent layer with optional border and
    ;; valid days have a text layer holding the day number. 
    ;; the day of the month is "0" if cell is not in month
    ;; 
    (if (= layout 2) 
      (while (> (- (+ firstday (vector-ref days-in-month month)) i) 35)
        (set! frames (cons (create-cell-frame (car x's) ; cell upper-left x
                                               (car y's) ; cell upper-left y
                                               (round (- (cadr x's) (car x's))) ; width
                                               (round (- (cadr y's) (car y's)))) ; height
                                               frames))
        (let* (
            (date (+ (- 36 firstday) i))
            (date-str (number->string date))
            )
          (set! cal-days (cons (create-cell-text date-str number-font number-fontsize gravity (car frames)) cal-days))
          )
        (set! i (+ i 1))
        (set! x's (cdr x's))
        (set! col (+ col 1))
        )
      )
    (let* (
        (bindle-x (car x's))
        )
      (while (< i firstday)
        (set! i (+ i 1))
        (set! x's (cdr x's))
        )
      (unless (= i col)
        (set! frames (cons (create-cell-frame bindle-x ; cell upper-left x
                                               (car y's) ; cell upper-left y
                                               (round (- (car x's) bindle-x)) ; width
                                               (round (- (cadr y's) (car y's)))) ; height
                                               frames))
        (set! col i)
        )
      )
    (while (< row total-rows)
      (while (and (< col 7) (< i (+ (vector-ref days-in-month month) firstday)))
        (set! frames (cons (create-cell-frame (car x's) ; cell upper-left x
                                               (car y's) ; cell upper-left y
                                               (round (- (cadr x's) (car x's))) ; width
                                               (round (- (cadr y's) (car y's)))) ; height
                                               frames))
        (let* (
            (date (+ (- i firstday) 1))
            (date-str (if (and (= justify? TRUE) (< date 10))
                          (string-append " " (number->string date))
                          (number->string date)))
            (double-day 0)
            (cal-day 0)
            )
          (set! cal-day (create-cell-text date-str number-font number-fontsize gravity (car frames)))
          (if (= layout 3) ;; if needed, squeeze two dates into text cell (e.g., 23/30, 24/31)
            (when (and (> (+ firstday (vector-ref days-in-month month)) 35) 
                       (= row 5)
                       (<= (+ date 7) (vector-ref days-in-month month)))

              (gimp-drawable-edit-clear cal-day)
              (set! double-day (create-cell-text date-str number-font (* number-fontsize 0.5) 0 cal-day))
              (set! cal-day (car (gimp-image-merge-down image double-day EXPAND-AS-NECESSARY)))
              (set! double-day (create-cell-text (number->string (+ date 7)) number-font (* number-fontsize 0.5) 8 cal-day))
              (set! cal-day (car (gimp-image-merge-down image double-day EXPAND-AS-NECESSARY)))
              )
            )
          (set! cal-days (cons cal-day cal-days))
          )
        (set! i (+ i 1))
        (set! x's (cdr x's))
        (set! col (+ col 1))
        )
      (unless (or (< i (+ (vector-ref days-in-month month) firstday)) (= col 7))
        (let* (
            (bindle-x (car x's))
            )
          (while (< col 7)
            (set! i (+ i 1))
            (set! x's (cdr x's))
            (set! col (+ col 1))
            )
          (set! frames (cons (create-cell-frame bindle-x ; cell upper-left x
                                                 (car y's) ; cell upper-left y
                                                 (round (- (car x's) bindle-x)) ; width
                                                 (round (- (cadr y's) (car y's)))) ; height
                                                 frames))
          (set! i (+ i 1))
          (set! x's (cdr x's))
          (set! col (+ col 1))
          (if (= col 7)
            (set! col 0)
            )
          )
        )
      (set! row (+ row 1))
      (set! col 0)
      (set! x's X's)
      (set! y's (cdr y's))
      )
    (gimp-image-set-selected-layers image (vector bg-layer))
    (set! frame-layer (car (gimp-layer-new-from-drawable bg-layer image)))
    (gimp-image-insert-layer image frame-layer 0 -1)
    (gimp-layer-add-alpha frame-layer)
    (gimp-selection-none image)
    (gimp-drawable-edit-clear frame-layer)
    (gimp-context-set-background border-color)
    (sg-calendar-rect-select image x1 y1 (round (- x2 x1)) (round (- y2 y1)))
    (gimp-selection-invert image)
    (unless (= border 0)
      (gimp-drawable-edit-fill  frame-layer FILL-BACKGROUND)
      )
    (map (lambda (x) (gimp-item-set-visible x FALSE)) visibles)
    (map (lambda (x) (gimp-item-set-visible x FALSE)) cal-days)
    (set! frame-layer (car (gimp-image-merge-visible-layers image EXPAND-AS-NECESSARY)))
    (gimp-item-set-visible frame-layer FALSE)
    (map (lambda (x) (gimp-item-set-visible x TRUE)) cal-days)
    (set! dates-layer (car (gimp-image-merge-visible-layers image EXPAND-AS-NECESSARY)))
    (gimp-layer-resize dates-layer
                       (car (gimp-drawable-get-width frame-layer))
                       (car (gimp-drawable-get-height frame-layer))  
                       (- (car (gimp-drawable-get-offsets dates-layer)) (car (gimp-drawable-get-offsets frame-layer)))
                       (- (cadr (gimp-drawable-get-offsets dates-layer)) (cadr (gimp-drawable-get-offsets frame-layer))))
    (map (lambda (x) (gimp-item-set-visible x TRUE)) visibles)
    (gimp-item-set-visible frame-layer TRUE)
    (when (= show-title? TRUE)
      (set! title-layer
            (car (gimp-text-font image -1
                                 (+ x1 (/ (- (- x2 x1) (car title-extents)) 2))
                                 (+ y1 (/ (- title-band (cadr title-extents)) 2))
                                 title-string 0 TRUE title-fontsize text-font)))
      (gimp-item-set-name title-layer (string-append title-string " heading")))
    (gimp-item-set-name dates-layer title-string)
    (gimp-item-set-name frame-layer (vector-ref months month))
    (gimp-context-set-background orig-bg)
    (gimp-displays-flush)
    (gimp-context-pop)
    (sg-calendar-load-selection image orig-sel)
    (gimp-image-remove-channel image orig-sel)
    (gimp-image-remove-layer image bg-layer)
    (gimp-image-set-selected-layers image (vector drawable))
    (gimp-image-undo-group-end image)
    (if (= show-title? TRUE)
      (list dates-layer frame-layer title-layer)
      (list dates-layer frame-layer))
    )
  )

;; Public single-month entry point: render the month/year heading.
(define (210-calendar-month image drawable lang month year show-title? sunday? letters-in-day layout text-font number-font fontsize% justify? border border-color gravity)
  (210-calendar-month-internal image (sg-calendar-pick-layer image drawable)
                               lang month year sunday? letters-in-day layout
                               text-font number-font fontsize% justify? border border-color gravity show-title?))

(define (210-calendar-year orig-image orig-drawable
                                    lang
                                    year
                                    start-month
                                    end-choice
                                    num-cols
                                    padding
                                    show-year-title? sunday? letters-in-day layout text-font number-font fontsize% justify? border border-color gravity)
  (define (algebraic-prog start end elements)
    (if (= elements 1)
        (list start) ; a single row or column: nothing to distribute
        (let ((elements (inexact->exact elements))
              (incr (if (zero? start)
                        (/ end (- elements 1))
                        (/ (- (/ end start) 1) (- elements 1)))))
          (let loop ((cnt (- elements 1))
                     (lis (if (zero? start) '(0) '(1)))
                     )
            (if (zero? cnt)
                (if (zero? start)
                    (reverse lis)
                    (map * (reverse lis) (make-list elements start)))
                (loop (- cnt 1) (cons (+ (car lis) incr) lis)))))))

  (set! orig-drawable (sg-calendar-pick-layer orig-image orig-drawable))

  ;; Render directly in the original image. Keep the user's selection and
  ;; intersect it with each month cell, following Calendar Month's copy/paste
  ;; workflow. No temporary image or display is created.
  (let* ((orig-x (car (gimp-drawable-get-offsets orig-drawable)))
         (orig-y (cadr (gimp-drawable-get-offsets orig-drawable)))
         (selection-empty? (= (car (gimp-selection-is-empty orig-image)) TRUE))
         (orig-selection (car (gimp-selection-save orig-image)))
         (mask-bounds (gimp-drawable-mask-intersect orig-drawable))
         (region-x 0)
         (region-y 0)
         (width 0)
         (height 0)
         ;; The "End month" list starts with December, so that it is the default.
         (end-month (modulo (+ end-choice 11) 12))
         (month-count (+ (modulo (- end-month start-month) 12) 1))
         (num-cols (min (truncate num-cols) month-count))
         (num-rows (ceiling (/ month-count num-cols)))
         (w 0)
         (h 0)
         (w-sel 0)
         (h-sel 0)
         (row-height 0)
         (grid-height 0)
         (x 0)
         (y 0)
         (x-offsets '())
         (y-offsets '())
         (month 0)
         (month-index 0)
         (month-year 0)
         (month-fontsize 6)
         (month-title-band 0)
         (month-title-y 0)
         (extents '())
         (year-title-string
          (if (< end-month start-month)
              (string-append (number->string year) " - " (number->string (+ year 1)))
              (number->string year)))
         (year-title-band 0)
         (year-title-fontsize 6)
         (year-title-extents '())
         (year-title-layer 0)
         )
    (gimp-image-undo-group-start orig-image)

    (when (not (= RGB (car (gimp-image-get-base-type orig-image))))
      (gimp-image-convert-rgb orig-image))

    ;; Use the selection/drawable intersection as the calendar's working area.
    ;; mask-intersect coordinates are relative to the drawable.
    (if selection-empty?
        (begin
          (set! region-x orig-x)
          (set! region-y orig-y)
          (set! width (car (gimp-drawable-get-width orig-drawable)))
          (set! height (car (gimp-drawable-get-height orig-drawable))))
        (begin
          (set! region-x (+ orig-x (cadr mask-bounds)))
          (set! region-y (+ orig-y (caddr mask-bounds)))
          (set! width (cadddr mask-bounds))
          (set! height (car (cddddr mask-bounds)))))

    (set! w (floor (/ width num-cols)))
    (set! h (floor (/ height num-rows)))
    (set! w-sel (/ (- width (* width padding 0.01)) num-cols))

    ;; Divide the available height into distinct month rows. Each row contains
    ;; a title strip followed by its own grid area. Do not make the grid height
    ;; equal to its width: that caused the rows to overlap vertically.
    (if (= show-year-title? TRUE)
        (set! year-title-band (max 1 (round (* height 0.09))))
        (set! year-title-band 0))
    (set! row-height (/ (- height year-title-band) num-rows))
    (set! month-title-band (max 1 (round (* row-height 0.18))))
    (set! grid-height (- row-height month-title-band))
    (set! h-sel grid-height)
    (set! month-fontsize
          (apply min
                 (map (lambda (month-name)
                        (sg-calendar-calc-fontsize month-name text-font 80
                                                   w-sel (* month-title-band 0.85)))
                      (list-ref sg-calendar-months lang))))

    ;; Give the optional year heading its own band above the month rows.
    ;; It uses the same text-font as the month names and weekday labels.
    (when (= show-year-title? TRUE)
      (set! year-title-fontsize
            (sg-calendar-calc-fontsize year-title-string text-font 85
                                       width (* year-title-band 0.85)))
      (set! year-title-extents
            (gimp-text-get-extents-font year-title-string
                                        year-title-fontsize text-font)))

    ;; Grid top positions are spaced by the complete row height. The month
    ;; title is drawn in the title strip immediately above each grid.
    (set! y (+ year-title-band month-title-band))
    (set! y-offsets
          (map truncate
               (algebraic-prog y
                               (+ y (* (- num-rows 1) row-height))
                               num-rows)))

    ;; Render each month directly into the original image. Reload the original
    ;; selection before each cell, then intersect it with that cell rectangle.
    (while (pair? y-offsets)
      (set! x-offsets
            (if (= num-cols 1)
                (list (truncate (/ (- width w-sel) 2))) ; center a single column
                (map truncate (algebraic-prog 0 (- width w-sel) num-cols))))
      (while (and (pair? x-offsets) (< month month-count))
        (set! x (car x-offsets))
        (set! y (car y-offsets))
        ;; Calendar month (0-11) and year of this cell
        (set! month-index (modulo (+ start-month month) 12))
        (set! month-year (+ year (quotient (+ start-month month) 12)))

        (sg-calendar-load-selection orig-image orig-selection)
        (gimp-context-push)
        (gimp-context-set-feather FALSE)
        (if selection-empty?
            (gimp-image-select-rectangle orig-image CHANNEL-OP-REPLACE
                                        (+ region-x x) (+ region-y y)
                                        w-sel h-sel)
            (gimp-image-select-rectangle orig-image CHANNEL-OP-INTERSECT
                                        (+ region-x x) (+ region-y y)
                                        w-sel h-sel))
        (gimp-context-pop)

        (unless (= (car (gimp-selection-is-empty orig-image)) TRUE)
          (210-calendar-month-internal orig-image orig-drawable lang month-index month-year
                                       sunday? letters-in-day layout text-font
                                       number-font fontsize% justify? border
                                       border-color gravity FALSE))

        (set! extents
              (gimp-text-get-extents-font
               (list-ref (list-ref sg-calendar-months lang) month-index)
               month-fontsize text-font))
        (set! month-title-y
              (+ region-y y (- month-title-band)
                 (/ (- month-title-band (cadr extents)) 2)))
        (set! year-title-layer
              (car (gimp-text-font orig-image -1
                                   (+ region-x x
                                      (/ (- w-sel (car extents)) 2))
                                   month-title-y
                                   (list-ref (list-ref sg-calendar-months lang) month-index)
                                   0 TRUE month-fontsize text-font)))

        (set! x-offsets (cdr x-offsets))
        (set! month (+ month 1)))
      (set! y-offsets (cdr y-offsets)))

    ;; Add the optional year heading above the twelve-month grid.
    (when (= show-year-title? TRUE)
      (set! year-title-layer
            (car (gimp-text-font orig-image -1
                                 (+ region-x
                                    (/ (- width (car year-title-extents)) 2))
                                 (+ region-y
                                    (/ (- year-title-band
                                          (cadr year-title-extents)) 2))
                                 year-title-string 0 TRUE
                                 year-title-fontsize text-font)))
      (gimp-item-set-name year-title-layer
                          (string-append year-title-string " heading")))

    ;; Restore the exact selection the user had before running the script.
    (sg-calendar-load-selection orig-image orig-selection)
    (gimp-image-remove-channel orig-image orig-selection)
    (gimp-image-set-selected-layers orig-image (vector orig-drawable))
    (gimp-image-undo-group-end orig-image)
    (gimp-displays-flush)
    )
  )

(script-fu-register "210-calendar-month"
  "Calendar Month"
  "Generate a calendar overlay for current layer"
  "Saul Goode"
  "Saul Goode"
  "10/26/09, updated Jan 2012"
  "*"
  SF-IMAGE    "Image"    -1
  SF-DRAWABLE "Drawable"  -1
  SF-OPTION "Calendar language" sg-calendar-languages
  SF-OPTION "Month" (car sg-calendar-months)
  SF-ADJUSTMENT "Year\nAbove 2050 if error, add or remove 1 year, run\nthen re-run with the year you wanted" '( 2027 1753 2099 1 10 0 0 )
  SF-TOGGLE "Add the Month Year on top" TRUE
  SF-TOGGLE "<- Check if Sunday is the first day of the week" FALSE
  SF-OPTION "Day naming format (1, 2 or 3 letters)" '("S M T ..." "Su Mo Tu ..." "Sun Mon Tue ...")
  SF-OPTION "Date Grid layout (6 rows or 5 rows)" '( "Allow 6-week span" "Force 6-week span" "Wrap Week 6 to Week 1" "Wrap Week 6 to Week 5")
  SF-FONT "Text font (for days names)" "Sans" 
  SF-FONT "Number font (for the dates)" "Sans" 
  SF-ADJUSTMENT "Font Size (% of maximum space in a cell)" '( 60 0 100 1 10 0 0)
  SF-TOGGLE "Right Justify: Affect/align numbers with one digit only" TRUE
  SF-ADJUSTMENT "Grid border width (0 = No grid)" '( 1 0 10 1 1 0 0 )
  SF-COLOR "Grid border color" '(256 256 256)
  SF-OPTION "Date Position in a cell" '("top-left" "top-center" "top-right" "left-center" "center" "right-center" "bottom-left" "bottom-center" "bottom-right" "center")
  )
(script-fu-menu-register "210-calendar-month" "<Image>/Filters/Render/Calendar")


(script-fu-register "210-calendar-year"
  "Calendar Year"
  "Generate a calendar for current layer"
  "Saul Goode"
  "Saul Goode"
  "Dec 2010, updated Jan 2012"
  "*"
  SF-IMAGE    "Image"    -1
  SF-DRAWABLE "Drawable"  -1
  SF-OPTION "Calendar language" sg-calendar-languages
  SF-ADJUSTMENT "Year:\nAbove 2050 if error, add or remove 1 year, run\nthen re-run with the year you wanted" '( 2027 1753 2099 1 10 0 0 )
  SF-OPTION "Start month:" (car sg-calendar-months)
  SF-OPTION "End month:" (cons "December" (reverse (cdr (reverse (car sg-calendar-months)))))
  SF-ADJUSTMENT "Columns" '( 4 1 12 1 10 0 0 )
  SF-ADJUSTMENT "Padding (% space/banner between rows):\nMake the months' names bigger\nbut the months' grids become smaller" '( 14 0 80 1 10 0 0 )
  SF-TOGGLE "Add the year on the top" TRUE
  SF-TOGGLE "<- Check if Sunday is the first day of the week" FALSE
  SF-OPTION "Day naming format (1, 2 or 3 letters)" '("S M T ..." "Su Mo Tu ..." "Sun Mon Tue ...")
  SF-OPTION "Date Grid layout (6 rows or 5 rows)" '( "Allow 6-week span" "Force 6-week span" "Wrap Week 6 to Week 1" "Wrap Week 6 to Week 5")
  SF-FONT "Text font (for days and months names)" "Sans" 
  SF-FONT "Number font (for the dates)" "Sans" 
  SF-ADJUSTMENT "Font Size (% of maximum space in a cell)" '( 60 0 100 1 10 0 0)
  SF-TOGGLE "Right Justify: Affect/align numbers with one digit only" TRUE
  SF-ADJUSTMENT "Grid border width (0 = No grid)" '( 1 0 10 1 1 0 0 )
  SF-COLOR "Grid border color" '(256 256 256)
  SF-OPTION "Date Position in a cell" '("top-left" "top-center" "top-right" "left-center" "center" "right-center" "bottom-left" "bottom-center" "bottom-right" "center")
  )
(script-fu-menu-register "210-calendar-year" "<Image>/Filters/Render/Calendar")

;====================================
; - Papercraft Calendar Dodecahedron
;====================================

; 2026/12/09 > Ported to GIMP 3.2 and improved by PixLab (Patice Laborda)
;
; Requirements:
; - calendar-gimp3.scm must be in the same scripts folder. It draws each month
;   and provides the month names.
; - Download here > https://github.com/PatLabGit/GIMP-Stuff
; - If it is missing, a message is shown.
; - Install in the GIMP 3.2 scripts folder, for example:
;
;   ~/.config/GIMP/3.2/scripts/ on Linux
;   %APPDATA%\GIMP\3.2\scripts on Windows.
;   ~/Library/Application Support/GIMP/3.2/scripts on macOS

; Changes:
; - Updated to the GIMP 3 procedures (paths, layers, text, rotation, autocrop).
; - Pentagon geometry is now computed directly; paths are only used to draw
;   the fold lines and are kept in the image.
; - Months and pictures are copied as layers (no more floating selections).
; - Fixed: pictures are now merged into their "All facets" layer.
; - Months are drawn with Calendar Month, so all 20 languages are available.

; Calendars and languages:
; - Months are drawn with 210-calendar-month from calendar-gimp3.scm.
;   The old copy of the translations (15 languages) is removed. The script now
;   shares the 20 languages of calendar-gimp3.scm.
; - The script no longer overwrites sg-calendar-languages. Its list has its
;   own name, sg-dodeca-languages, because the loading order of scripts is
;   not guaranteed.
; - Hungarian weekdays now start on Monday (they started on Sunday).
; - Years up to 2099 (it was 2050). Default year 2027.
;
; Pictures on the faces:
; - Fixed: the pictures were never gathered into the "All facets" layer.
; - Pictures are cut to the pentagon with a polygon selection.
; - The picture image is no longer touched (no selection saved,
;   no undo freeze).
; - Layer groups are supported (a group counts as one picture).
; - Pictures are used from the bottom layer up (January first) and repeat
;   when there are fewer than 12.
; - GIMP 3 has no chain link on layers. It is replaced by the new option
;   "Scale pictures to fill the faces" (on by default). On: the picture covers
;   the face and is centered. Off: the picture keeps its size, upper-left part.
; - If "Use facet image" is checked with no valid image, a message is shown
;   and the calendar is made without pictures.
;
; - Fixed: banner text size now fits all twelve months, not only January.
; - Fold lines are now a thin grey line stroke, scaled to the edge length.
; - Layers: Folds, All text, All facets, Background. One path per face
;   (named after its month) and one path named "Tabs" are kept in the image.
;
; Glue tabs:
; - New option "Glue tabs on every seam" (on by default). A dodecahedron has
;   19 seams but the original net only had 8 tabs, so 11 seams had to be
;   taped. Now every seam has exactly one tab.
; - Each tab goes on one of the two edges that meet when the model is folded.
;   The table sg-dodeca-tabs below was computed by folding the net in 3D.
; - All tabs have the same depth. Where the gap between two faces is narrow
;   (36 degrees), the tab is slanted (30 degrees) so that it never covers a
;   neighbouring face or another tab.
; - Unchecked: the original 8 tabs only.
;
; Name:
; - Last but not least, I changed the name from "Platonic Calendar" to
;   "Papercraft calendar (dodecahedron)". Although "Platonic" is technically
;   correct, since a dodecahedron is one of the five Platonic solids, almost
;   nobody browsing a menu will know what that means. A name should tell
;   people what they're getting.
;===============================
; This program is free software; you can redistribute it and/or modify
; it under the terms of the GNU General Public License as published by
; the Free Software Foundation; either version 2 of the License, or
; (at your option) any later version.
;
; This program is distributed in the hope that it will be useful,
; but WITHOUT ANY WARRANTY; without even the implied warranty of
; MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
; GNU General Public License for more details.
; http://chiselapp.com/user/saulgoode/repository/script-fu/wiki?name=sg-platonic-calendar
; http://gimpchat.com/viewtopic.php?f=9&t=1003
;===============================
; Original script by Saul Goode.
;===============================

;; Same order as sg-calendar-languages in calendar-gimp3.scm. It has its own
;; name because the loading order of scripts is not guaranteed.
(define sg-dodeca-languages
  '("English" "Deutsch" "Italiano" "Español" "Français" "Magyar" "Polski" "Українська"
    "Srpski (latinica)" "Српски (ћирилица)" "Hrvatski" "Slovenščina"
    "Македонски" "Svenska" "Русский" "Català"
    "Português" "Nederlands" "日本語" "繁體中文（台灣）"))

(define (script-fu-sg-platonic-calendar edge-length
                                        ym-layout ; 0 = under, 1=year-month, 2=month-year, 3=equal, 4=lg month, 5=lg yr
                                        ; the following are common to the calendar script
                                        lang year sunday? letters-in-day
                                        layout text-font number-font font-size%
                                        justify? gravity
                                        use-facet-image facet-image fit-pictures?
                                        all-tabs?)

  (define pi (* 4 (atan 1)))
  (define (deg->rad x) (/ (* x pi) 180))

  ;; Height of one month image (banner + calendar)
  (define month-height (ceiling (/ (* edge-length 7) 6)))

  ;;; Geometry -----------------------------------------------------------
  ;; A pentagon is a list of five points (x . y).

  ;; Point at distance 'len' from 'p' in direction 'angle' (degrees)
  (define (move p len angle)
    (cons (+ (car p) (* len (cos (deg->rad angle))))
          (+ (cdr p) (* len (sin (deg->rad angle))))))

  ;; Direction (degrees) of the segment from p to q
  (define (direction p q)
    (/ (* 180 (atan (- (cdr q) (cdr p)) (- (car q) (car p)))) pi))

  ;; Pentagon starting at point 'p', with its first edge in direction 'angle'
  (define (make-pent p angle)
    (let loop ((i 0) (p p) (points '()))
      (if (= i 5)
          (reverse points)
          (loop (+ i 1)
                (move p edge-length (+ angle (* 72 i)))
                (cons p points)))))

  ;; (point angle) of edge 'index'
  (define (pent-edge pent index)
    (let ((p (list-ref pent index))
          (q (list-ref pent (modulo (+ index 1) 5))))
      (list p (direction p q))))

  ;; Same pentagon, travelled in the opposite direction
  (define (reverse-pent pent)
    (cons (car pent) (reverse (cdr pent))))

  ;; Neighbour of 'pent' across edge 'index' of its reversed outline
  (define (neighbour pent index)
    (let ((edge (pent-edge (reverse-pent pent) index)))
      (make-pent (car edge) (cadr edge))))

  ;; Glue tabs. Each entry is (face edge start-angle end-angle):
  ;;   face  = 0 (January) to 11 (December)
  ;;   edge  = 0 to 4, the edge of that face that carries the tab
  ;;   angles (degrees) = slant of the two sides of the tab (72 = standard).
  ;; The first 8 are the original tabs. The other 11 complete the 19 seams.
  ;; Slanted ends (30) are where the space between two faces is narrow.
  (define sg-dodeca-tabs
    '((2 2 72 72) (2 3 72 72) (3 2 72 72) (3 3 72 72)
      (4 2 72 72) (4 3 72 72) (5 2 72 72) (5 3 72 72)
      (1 1 30 72) (1 3 72 72) (1 4 72 30) (2 1 30 72) (3 1 30 72)
      (4 1 30 72) (6 1 30 72) (6 4 72 30) (7 1 30 72) (8 1 30 72)
      (10 4 72 30)))

  ;; Outline of one glue tab on edge 'edge' of a pentagon: the two sides and
  ;; the outer edge (the edge of the pentagon itself is not part of it).
  ;; All tabs have the same depth, whatever their slant.
  (define (tab-points pent edge start-angle end-angle)
    (let* ((depth (* (/ edge-length 3) (sin (deg->rad 72))))
           (p (list-ref pent edge))
           (q (list-ref pent (modulo (+ edge 1) 5)))
           (a (direction p q)))
      (list p
            (move p (/ depth (sin (deg->rad start-angle))) (- a start-angle))
            (move q (/ depth (sin (deg->rad end-angle))) (+ a 180 end-angle))
            q)))

  (define (make-path image name points closed?)
    (let* ((path (car (gimp-path-new image name)))
           (stroke 0))
      (gimp-image-insert-path image path 0 0)
      (set! stroke (car (gimp-path-bezier-stroke-new-moveto
                          path (car (car points)) (cdr (car points)))))
      (for-each (lambda (p)
                  (gimp-path-bezier-stroke-lineto path stroke (car p) (cdr p)))
                (cdr points))
      (if closed?
          (gimp-path-stroke-close path stroke))
      path))

  ;; The first n items of a list
  (define (first-tabs lst n)
    (if (or (= n 0) (null? lst))
        '()
        (cons (car lst) (first-tabs (cdr lst) (- n 1)))))

  ;; One open path holding several strokes (one polyline each)
  (define (make-strokes-path image name polylines)
    (let ((path (car (gimp-path-new image name))))
      (gimp-image-insert-path image path 0 0)
      (for-each (lambda (points)
                  (let ((stroke (car (gimp-path-bezier-stroke-new-moveto
                                       path (car (car points)) (cdr (car points))))))
                    (for-each (lambda (p)
                                (gimp-path-bezier-stroke-lineto path stroke (car p) (cdr p)))
                              (cdr points))))
                polylines)
      path))

  ;;; Layers -------------------------------------------------------------

  (define (image-layers image)
    (vector->list (car (gimp-image-get-layers image))))

  ;; Copy 'drawable' on top of 'image' and return the new layer
  (define (copy-layer image drawable)
    (let ((layer (car (gimp-layer-new-from-drawable drawable image))))
      (gimp-image-insert-layer image layer 0 0)
      (gimp-item-set-visible layer TRUE)
      layer))

  ;; Place the upper-left corner of 'layer' at 'edge' and rotate it around
  ;; that point to follow the edge
  (define (place-on-edge layer edge x-shift)
    (let ((x (car (car edge)))
          (y (cdr (car edge))))
      (gimp-layer-set-offsets layer (round (- x x-shift)) (round y))
      (gimp-item-transform-rotate layer (deg->rad (cadr edge)) FALSE x y)))

  (define (autocrop image layer)
    (gimp-image-set-selected-layers image (vector layer))
    (gimp-image-autocrop-selected-layers image layer))

  (define (add-text image text size)
    (let ((layer (car (gimp-text-font image -1 0 0 text 0 TRUE size text-font))))
      (autocrop image layer)
      layer))

  (define (layer-width layer) (car (gimp-drawable-get-width layer)))
  (define (layer-height layer) (car (gimp-drawable-get-height layer)))

  ;;; Months -------------------------------------------------------------

  (define (month-name month)
    (list-ref (list-ref sg-calendar-months lang) month))

  ;; Create a temporary image holding the calendar grid of one month.
  ;; Returns (image banner-height)
  (define (render-grid month)
    (let* ((image (car (gimp-image-new edge-length month-height RGB)))
           (layer (car (gimp-layer-new image "tmp" edge-length edge-length
                                       RGBA-IMAGE 100 LAYER-MODE-NORMAL)))
           (dates 0))
      (gimp-image-undo-disable image)
      (gimp-image-insert-layer image layer 0 0)
      (gimp-drawable-fill layer FILL-TRANSPARENT)
      (gimp-layer-set-offsets layer 0 (- month-height edge-length))
      (set! dates (car (210-calendar-month image layer lang month year
                                           FALSE      ; no title
                                           sunday? letters-in-day layout
                                           text-font number-font font-size%
                                           justify?
                                           0          ; no borders
                                           '(0 0 0)   ; border color (ignored)
                                           gravity)))
      (autocrop image dates)
      ;; Free space above the weekday names
      (list image (cadr (gimp-drawable-get-offsets dates)))))

  (define (make-months target pents)
    (let* ((grids (map render-grid '(0 1 2 3 4 5 6 7 8 9 10 11)))
           (min-banner (apply min (map cadr grids)))
           (year-name (number->string year))
           (names (list-ref sg-calendar-months lang))
           (banners (cond ((= ym-layout 1)
                           (map (lambda (x) (string-append year-name "  " x)) names))
                          ((= ym-layout 2)
                           (map (lambda (x) (string-append x "  " year-name)) names))
                          (else names)))
           (ratio (cond ((= ym-layout 4) 0.35)
                        ((= ym-layout 5) 0.60)
                        (else 0.50)))
           (month-size (apply min
                              (map (lambda (banner)
                                     (sg-calendar-calc-fontsize
                                       banner text-font
                                       (if (= ym-layout 0) 90 100)
                                       edge-length
                                       (if (< ym-layout 3)
                                           min-banner
                                           (truncate (* min-banner (- 1 ratio))))))
                                   banners)))
           (year-size (if (< ym-layout 3)
                          month-size
                          (sg-calendar-calc-fontsize year-name text-font 100 edge-length
                                                     (truncate (* min-banner ratio))))))
      (let loop ((month 0) (grids grids) (pents pents) (banners banners) (layers '()))
        (if (null? pents)
            layers
            (let* ((image (car (car grids)))
                   (banner-height (cadr (car grids)))
                   (text (add-text image (car banners) month-size))
                   (merged 0)
                   (copy 0))
              (if (< ym-layout 3)
                  (begin ; single line of banner text above the calendar
                    (gimp-layer-set-offsets
                      text
                      (round (/ (- edge-length (layer-width text)) 2))
                      (round (+ 2 (/ (- banner-height (layer-height text)) 2))))
                    (if (= ym-layout 0) ; year underneath the calendar
                        (let ((footer (add-text image year-name year-size)))
                          (gimp-layer-set-offsets
                            footer
                            (round (/ (- edge-length (layer-width footer)) 2))
                            month-height)
                          (gimp-image-resize image edge-length
                                             (+ month-height (layer-height footer))
                                             0 0))))
                  (begin ; year above month
                    (gimp-layer-set-offsets
                      text
                      (round (/ (- edge-length (layer-width text)) 2))
                      (round (+ 2
                                (* banner-height ratio)
                                (/ (- (* banner-height (- 1 ratio)) (layer-height text)) 2))))
                    (let ((top (add-text image year-name year-size)))
                      (gimp-layer-set-offsets
                        top
                        (round (/ (- edge-length (layer-width top)) 2))
                        (round (+ 1 (/ (- (cadr (gimp-drawable-get-offsets text))
                                          (layer-height top))
                                       2)))))))
              (set! merged (car (gimp-image-merge-visible-layers image CLIP-TO-IMAGE)))
              (gimp-layer-resize-to-image-size merged)
              (set! copy (copy-layer target merged))
              (gimp-item-set-name copy (month-name month))
              (place-on-edge copy (pent-edge (car pents) 0) 0)
              (gimp-image-delete image)
              (loop (+ month 1) (cdr grids) (cdr pents) (cdr banners)
                    (cons copy layers)))))))

  ;;; Pictures -----------------------------------------------------------

  ;; Copy one layer of 'facet-image' onto each face. Layers are used bottom
  ;; to top (January first) and repeated if there are fewer than twelve.
  (define (copy-facets target facet-image pents)
    (let* ((sources (reverse (image-layers facet-image)))
           (count (length sources))
           (x (ceiling (* edge-length (cos (deg->rad 72)))))
           (width (+ 1 edge-length (* 2 x)))
           (height (ceiling (+ 1 (* edge-length (+ (cos (deg->rad 18))
                                                   (sin (deg->rad 36)))))))
           (frame (make-pent (cons x 0) 0))
           (segments (list->vector
                       (apply append (map (lambda (p) (list (car p) (cdr p))) frame)))))
      (let loop ((month 0) (pents pents) (layers '()))
        (if (null? pents)
            layers
            (let* ((image (car (gimp-image-new width height RGB)))
                   (layer (copy-layer image (list-ref sources (modulo month count))))
                   (copy 0))
              (gimp-image-undo-disable image)
              (if (= fit-pictures? TRUE)
                  (let* ((w (layer-width layer))
                         (h (layer-height layer))
                         (scale (max (/ width w) (/ height h)))
                         (new-w (ceiling (* w scale)))
                         (new-h (ceiling (* h scale))))
                    (gimp-layer-scale layer new-w new-h FALSE)
                    (gimp-layer-set-offsets layer
                                            (round (/ (- width new-w) 2))
                                            (round (/ (- height new-h) 2))))
                  (gimp-layer-set-offsets layer 0 0))
              (set! layer (car (gimp-image-merge-visible-layers image CLIP-TO-IMAGE)))
              (gimp-layer-add-alpha layer)
              (gimp-layer-resize-to-image-size layer)
              (gimp-image-select-polygon image CHANNEL-OP-REPLACE segments)
              (gimp-selection-invert image)
              (gimp-drawable-edit-clear layer)
              (gimp-selection-none image)
              (set! copy (copy-layer target layer))
              (gimp-item-set-name copy (string-append (month-name month) " picture"))
              (place-on-edge copy (pent-edge (car pents) 0) x)
              ;; Pictures go just above the background, below the calendars
              (gimp-image-lower-item-to-bottom target copy)
              (gimp-image-raise-item target copy)
              (gimp-image-delete image)
              (loop (+ month 1) (cdr pents) (cons copy layers)))))))

  ;; Merge only the given layers, and name the result
  (define (merge-layers image layers name)
    (let ((merged 0))
      (for-each (lambda (l) (gimp-item-set-visible l FALSE)) (image-layers image))
      (for-each (lambda (l) (gimp-item-set-visible l TRUE)) layers)
      (set! merged (car (gimp-image-merge-visible-layers image EXPAND-AS-NECESSARY)))
      (gimp-item-set-name merged name)
      (gimp-layer-resize-to-image-size merged)
      (for-each (lambda (l) (gimp-item-set-visible l TRUE)) (image-layers image))
      merged))

  ;;; Main ---------------------------------------------------------------
  (define (build)
    (let* ((image (car (gimp-image-new (* 6 edge-length) (* 8 edge-length) RGB)))
           (background (car (gimp-layer-new image "Background"
                                            (* 6 edge-length) (* 8 edge-length)
                                            RGB-IMAGE 100 LAYER-MODE-NORMAL)))
           ;; the net: two "flowers" of six pentagons
           (jan (make-pent (cons (* 2.2 edge-length) (* 2.9 edge-length)) 252))
           (feb (neighbour jan 0))
           (mar (neighbour jan 1))
           (apr (neighbour jan 2))
           (may (neighbour jan 3))
           (jun (neighbour jan 4))
           (dec (neighbour (neighbour feb 2) 1))
           (jul (neighbour dec 1))
           (aug (neighbour dec 2))
           (sep (neighbour dec 3))
           (oct (neighbour dec 4))
           (nov (neighbour dec 0))
           (pents (list jan feb mar apr may jun jul aug sep oct nov dec))
           (text-layers '())
           (facet-layers '())
           (folds 0)
           (paths '()))
      (gimp-image-undo-disable image)
      (gimp-image-insert-layer image background 0 0)
      (gimp-drawable-fill background FILL-BACKGROUND)

      (set! text-layers (make-months image pents))

      (if (= use-facet-image TRUE)
          (if (= (car (gimp-image-id-is-valid facet-image)) TRUE)
              (set! facet-layers (copy-facets image facet-image pents))
              (gimp-message "No facet image: open your pictures as layers of one image, then select it in the dialog.")))

      (if (pair? facet-layers)
          (merge-layers image facet-layers "All facets"))
      (merge-layers image text-layers "All text")

      ;; Fold and cut lines
      (set! folds (car (gimp-layer-new image "Folds"
                                       (* 6 edge-length) (* 8 edge-length)
                                       RGBA-IMAGE 100 LAYER-MODE-NORMAL)))
      (gimp-image-insert-layer image folds 0 0)
      (gimp-drawable-fill folds FILL-TRANSPARENT)
      (set! paths
            (append
              (map (lambda (pent month) (make-path image (month-name month) pent #t))
                   pents '(0 1 2 3 4 5 6 7 8 9 10 11))
              (list (make-strokes-path
                      image "Tabs"
                      (map (lambda (tab)
                             (tab-points (list-ref pents (car tab)) (cadr tab)
                                         (caddr tab) (cadddr tab)))
                           (if (= all-tabs? TRUE)
                               sg-dodeca-tabs
                               (first-tabs sg-dodeca-tabs 8)))))))
      (gimp-context-set-foreground '(128 128 128))
      (gimp-context-set-stroke-method STROKE-LINE)
      (gimp-context-set-line-width (max 1 (round (/ edge-length 400))))
      (for-each (lambda (path) (gimp-drawable-edit-stroke-item folds path)) paths)

      (gimp-image-set-selected-layers image (vector background))
      (gimp-image-undo-enable image)
      (gimp-display-new image)))

  (if (not (defined? '210-calendar-month))
      (gimp-message "The dodecahedron calendar needs calendar-gimp3.scm in your GIMP scripts folder.")
      (begin
        (gimp-context-push)
        (gimp-context-set-opacity 100)
        (gimp-context-set-paint-mode LAYER-MODE-NORMAL)
        (gimp-context-set-feather FALSE)
        (gimp-context-set-antialias TRUE)
        (gimp-context-set-interpolation INTERPOLATION-CUBIC)
        (gimp-context-set-transform-direction TRANSFORM-FORWARD)
        (gimp-context-set-transform-resize TRANSFORM-RESIZE-ADJUST)
        (build)
        (gimp-context-pop)
        (gimp-displays-flush))))

(script-fu-register "script-fu-sg-platonic-calendar"
  "Papercraft calendar (dodecahedron)..."
  "Generate a dodecahedron with a monthly calendar on each face"
  "Saul Goode"
  "Saul Goode"
  "updated Dec 2026 by Patrice Laborda"
  ""
  SF-ADJUSTMENT "Edge length" '(400 100 1500 1 10 0 1)
  SF-OPTION "Banner format" '("Year at bottom" "Year then Month (horiz)" "Month then Year(horiz)"
                               "Year over Month equal size" "Large Month under Year" "Small Month under Year" )
  SF-OPTION "Language" sg-dodeca-languages
  SF-ADJUSTMENT "Year" '( 2027 1753 2099 1 10 0 1 )
  SF-TOGGLE "Sunday first" TRUE
  SF-OPTION "Day format" '("S M T ..." "Su Mo Tu ..." "Sun Mon Tue ...")
  SF-OPTION "Layout" '( "Allow 6-week span" "Force 6-week span" "Wrap Week 6 to Week 1" "Wrap Week 6 to Week 5")
  SF-FONT "Text font" "Sans-serif"
  SF-FONT "Number font" "Sans-serif"
  SF-ADJUSTMENT "Font Size (% of maximum)" '( 85 0 100 1 10 0 1)
  SF-TOGGLE "Right Justify" TRUE
  SF-OPTION "Date Position" '( "top-left" "top-center" "top-right" "left-center" "center" "right-center" "bottom-left" "bottom-center" "bottom-right")
  SF-TOGGLE "Use facet image" FALSE
  SF-IMAGE  "Facet image (one picture per layer)" -1
  SF-TOGGLE "Scale pictures to fill the faces" TRUE
  SF-TOGGLE "Glue tabs on every seam (19 instead of 8)" TRUE
  )

(script-fu-menu-register "script-fu-sg-platonic-calendar"
  "<Image>/Filters/Render/Calendar"
  )
