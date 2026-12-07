;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; This program is free software; you can redistribute it and/or modify it under the terms of the GNU General Public License 
; as published by the Free Software Foundation; either version 2 of the License, or (at your option) any later version.
; This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
; See the GNU General Public License for more details https://www.gnu.org/licenses/old-licenses/gpl-2.0.en.html
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Created by PixLab 2023/12/12
; Download > https://www.gimp-forum.net/Thread-Export-ALL-opened-images-in-GIMP-at-once-with-your-settings
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; GIMP 3.2.8 compatibility helpers
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (pxl-default-desktop-directory)
  (let* ((home (getenv "HOME"))
         (windows-home (getenv "USERPROFILE"))
         (base (if (and home (> (string-length home) 0))
                   home
                   windows-home)))
    (if (and base (> (string-length base) 0))
        (string-append base DIR-SEPARATOR "Desktop")
        "Desktop")))

(define (pxl-last-dot-index name index)
  (if (< index 0)
      -1
      (if (char=? (string-ref name index) #\.)
          index
          (pxl-last-dot-index name (- index 1)))))

(define (pxl-original-image-base-name image)
  (let* ((name (car (gimp-image-get-name image)))
         (dot (pxl-last-dot-index name (- (string-length name) 1))))
    (if (> dot 0)
        (substring name 0 dot)
        name)))

(define (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image extension keepName)
  (if (= keepName 1)
      (string-append inDir pathchar (pxl-original-image-base-name image) "." extension)
      (string-append inDir pathchar inFileName
                     (substring "0000000"
                                (string-length (number->string (+ inFileNumber i))))
                     (number->string (+ inFileNumber (- ii i)))
                     "." extension)))

; GIMP 3.2.8 uses the current file-*-export PDB procedures. The original
; script-fu-register and script-fu-menu-register registration remains supported.
; PNG gamma metadata is now managed by GIMP color management; the old gamma
; export switch was removed from the GIMP PDB.

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;    WEBP      ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-webp inDir inAskAfter inKeepName inFileName inFileNumber inPreset inLossLess inQuality inAlphaQuality inAnimation inLoop inMiniSize inKeyframe inExif inIPTC inXMP inThumbnail inDelay inForceDelay runChoice)
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)
          (isKeepName)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (webPreset)  
          (isLossless)    
          (qualityImage)
          (qualityAlpha)
          (isAnimation)
          (isLoop)
          (isMinimize)
          (keyframeNum)
          (isExif)
          (isIPTC)
          (isXMP)
          (isThumb)
          (delayNum)
          (isForceDelay)
          ; inURIName inBaseName
          ;(isURIName (car (gimp-image-get-uri image))) 
          ;(isBaseName (car (reverse (strbreakup (car (strbreakup isURIName ".")) "/"))))
        )
    (set! isKeepName
       (cond
       ((equal? inKeepName FALSE) 0 )
       ((equal? inKeepName TRUE) 1 )
       )
    )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! webPreset                      ; re-order as I did "Picture" first
        (cond
        ((equal? inPreset 0) 1 )
        ((equal? inPreset 1) 2 )
        ((equal? inPreset 2) 3 )
        ((equal? inPreset 3) 4 )
        ((equal? inPreset 4) 5 )
        ((equal? inPreset 5) 0 )
        )
    )
    (set! isLossless
       (cond
       ((equal? inLossLess FALSE) 0 )
       ((equal? inLossLess TRUE) 1 )
       )
    )
    (set! qualityImage inQuality )
    (set! qualityAlpha inAlphaQuality )
    (set! isAnimation
       (cond
       ((equal? inAnimation FALSE) 0 )
       ((equal? inAnimation TRUE) 1 )
       )
    )
    (set! isLoop
       (cond
       ((equal? inLoop FALSE) 0 )
       ((equal? inLoop TRUE) 1 )
       )
    )
    (set! isMinimize
       (cond
       ((equal? inMiniSize FALSE) 0 )
       ((equal? inMiniSize TRUE) 1 )
       )
    )
    (set! keyframeNum inKeyframe)    
    (set! isExif
       (cond
       ((equal? inExif FALSE) 0 )
       ((equal? inExif TRUE) 1 )
       )
    )
    (set! isIPTC
       (cond
       ((equal? inIPTC FALSE) 0 )
       ((equal? inIPTC TRUE) 1 )
       )
    )
    (set! isXMP
      (cond
       ((equal? inXMP FALSE) 0 )
       ((equal? inXMP TRUE) 1 )
      )
    )
    (set! isThumb
      (cond
       ((equal? inThumbnail FALSE) 0 )
       ((equal? inThumbnail TRUE) 1 )
      )
    )
    (set! delayNum inDelay)
    (set! isForceDelay
      (cond
       ((equal? inForceDelay FALSE) 0 )
       ((equal? inForceDelay TRUE) 1 )
      )
    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "webp" isKeepName))
     
          (file-webp-export isInteractive image newFileName -1
                       (list-ref '("picture" "photo" "drawing" "icon" "text" "default") inPreset)
                       isLossless qualityImage qualityAlpha
                       FALSE isLoop isMinimize keyframeNum delayNum isForceDelay isAnimation
                       isExif isIPTC isXMP TRUE isThumb)

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-webp" ; script-fu-register-filter for gimp 2.99
 "1 - As WebP..."
 "Export all opened images at once as WebP with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-OPTION     "Select a WebP Preset" (list "Picture" "Photo" "Drawing" "Icon" "Text" "Default")
 SF-TOGGLE     "Use lossless encoding" FALSE
 SF-ADJUSTMENT "Quality of the image" (list 90 0 100 1 1 0 SF-SLIDER)
 SF-ADJUSTMENT "Quality of Transparency" (list 90 0 100 1 1 0 SF-SLIDER)
 SF-TOGGLE     "Use Layers for Animation" FALSE
 SF-TOGGLE     "Loop Animation Infinitely" TRUE
 SF-TOGGLE     "Minimize Animation Size" FALSE
 SF-ADJUSTMENT "Maximum distance between key-frames:\n    0 = No Keyframes:\n    1 = All Frames are Keyframes" (list 50 0 10000 1 1 0 SF-SPINNER)
 SF-TOGGLE     "Save Exif Data" TRUE
 SF-TOGGLE     "Save IPTC Data" FALSE
 SF-TOGGLE     "Save XMP Data" FALSE
 SF-TOGGLE     "Save Thumbnail" FALSE
 SF-ADJUSTMENT "Delay to use between frames when unspecified" (list 100 0 10000 1 1 0 SF-SPINNER)
 SF-TOGGLE     "Use delay entered above for all frames" FALSE
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-webp" "<Image>/File/[Export]/Export All Images As")

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;  JPG  ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-jpg inDir inAskAfter inKeepName inFileName inFileNumber inQuality inSmooth inHuffman inProgressive inComment inSubsampling inBaseLine inMCU inDCT runChoice)
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)          
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (isHuffman)
          (qualityJPG)
          (smoothJPG)
          (isHuffman)
          (isProgressive)
          (commentString "")
          (subSamplingSet)
          (isBaseLine)
          (isMCU)
          (isDCT)
        )

    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! qualityJPG (/ inQuality 100))   ; I did put the setting on the UI of 0 <> 100 to be user friendly but the scale in file-jpeg-export is 0 <> 1 float 2 decimal
    (set! smoothJPG inSmooth )
    (set! isHuffman
       (cond
       ((equal? inHuffman FALSE) 0 )
       ((equal? inHuffman TRUE) 1 )
       )
    )
    (set! isProgressive
       (cond
       ((equal? inProgressive FALSE) 0 )
       ((equal? inProgressive TRUE) 1)
       )
    )
    (set! commentString inComment)
    (set! subSamplingSet                 ; re-order as I did put "best quality" first to be default if user don't change
      (cond
        (( equal? inSubsampling 0 ) 2 )
        (( equal? inSubsampling 1 ) 0 )
        (( equal? inSubsampling 2 ) 1 )
        (( equal? inSubsampling 3 ) 3 )
      )
    )
    (set! isBaseLine
       (cond
       ((equal? inBaseLine FALSE) 0 )
       ((equal? inBaseLine TRUE) 1 )
       )
    )
    (set! isMCU inMCU)    
    (set! isDCT                         ; re-order as I did put "FLOAT" first to be default if user don't change
      (cond
        (( equal? inDCT 0 ) 2 )
        (( equal? inDCT 1 ) 0 )
        (( equal? inDCT 2 ) 1 )
      )
    )       
    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "jpg" inKeepName))
     
      ; GIMP 3 JPEG export exposes an include-comment metadata flag, not the old custom text field.
           ; The comment text input is retained for dialog compatibility but cannot be injected by this PDB call.
           (file-jpeg-export isInteractive image newFileName -1
                       qualityJPG smoothJPG isHuffman isProgressive FALSE
                       (list-ref '("sub-sampling-1x1" "sub-sampling-2x2" "sub-sampling-2x1" "sub-sampling-1x2") inSubsampling)
                       isBaseLine isMCU
                       (list-ref '("float" "integer" "fixed") inDCT)
                       TRUE TRUE TRUE TRUE FALSE TRUE)

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-jpg"
 "2 - As JPG..."
 "Export all opened images at once as JPG with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-ADJUSTMENT "Image Quality ( > 95 Not recommended, RTM)" (list 88 0 100 1 1 0 SF-SLIDER)
 SF-ADJUSTMENT "Smoothing (can help reduce file size)" (list 0.00 0.00 1.00 0.01 0.01 2 SF-SLIDER)
 SF-TOGGLE     "Use optimized tables during Huffman coding" TRUE
 SF-TOGGLE     "Create progressive JPEG (NOT recommended for software compatibility)" FALSE
 SF-STRING     "Input a comment (legacy; GIMP 3 reads image metadata)" "@ made with GIMP"
 SF-OPTION     "Sub-sampling type" (list "4:4:4 (best quality)" "4:2:0 (chroma quartered)" "4:2:2 Horizontal (chroma halved)" "4:2:2 Vertical (chroma halved)")
 SF-TOGGLE     "Force baseline JPEG (recommended for software compatibility)" TRUE
 SF-ADJUSTMENT "Restart markers MCU rows (0 = no restart, recommended)" (list 0 0 64 1 1 0 SF-SPINNER)
 SF-OPTION     "DCT method to use" (list "Float" "Integer" "Fixed")
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-jpg" "<Image>/File/[Export]/Export All Images As")
 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;; 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;   PNG   ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-png inDir inAskAfter inKeepName inFileName inFileNumber inAdam inDeflate inBackground inGamma inOffset inResolution inDate inComment inTransparentColor runChoice)
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (isAdam)  
          (isDeflate)    
          (isBackground)
          (isGamma)
          (isOffset)
          (isResolution)
          (isDate)
          (isComment)
          (isTransparentColor)
        )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! isAdam
       (cond
       ((equal? inAdam FALSE) 0 )
       ((equal? inAdam TRUE) 1 )
       )
    )
    (set! isDeflate inDeflate )
    (set! isBackground
       (cond
       ((equal? inBackground FALSE) 0 )
       ((equal? inBackground TRUE) 1 )
       )
    )
    (set! isGamma
       (cond
       ((equal? inGamma FALSE) 0 )
       ((equal? inGamma TRUE) 1 )
       )
    )
    (set! isOffset
       (cond
       ((equal? inOffset FALSE) 0 )
       ((equal? inOffset TRUE) 1 )
       )
    )   
    (set! isResolution
       (cond
       ((equal? inResolution FALSE) 0 )
       ((equal? inResolution TRUE) 1 )
       )
    )
    (set! isDate
       (cond
       ((equal? inDate FALSE) 0 )
       ((equal? inDate TRUE) 1 )
       )
    )
    (set! isComment
      (cond
       ((equal? inComment FALSE) 0 )
       ((equal? inComment TRUE) 1 )
      )
    )
    (set! isTransparentColor
      (cond
       ((equal? inTransparentColor FALSE) 0 )
       ((equal? inTransparentColor TRUE) 1 )
      )
    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "png" inKeepName))
     
           ; GIMP 3 removed the PNG gamma toggle; color metadata is handled by GIMP.
           ; The old comment field is not part of the current PNG export PDB signature.
           (file-png-export isInteractive image newFileName -1
                      isAdam isDeflate isBackground isOffset isResolution isDate
                      isTransparentColor FALSE "auto"
                      TRUE TRUE TRUE TRUE FALSE isComment)

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-png"
 "3 - As PNG..."
 "Export all opened images at once as PNG with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-TOGGLE     "Use Adam7 interlacing?" FALSE
 SF-ADJUSTMENT "Compression factor (0-9)" (list 9 0 9 1 1 0 SF-SLIDER)
 SF-TOGGLE     "Save Background Color" TRUE
 SF-TOGGLE     "Save gamma (legacy; handled by GIMP 3 color management)" FALSE
 SF-TOGGLE     "Save layer offset" FALSE
 SF-TOGGLE     "Save resolution" TRUE
 SF-TOGGLE     "Save creation time" TRUE
 SF-TOGGLE     "Save comment" TRUE
 SF-TOGGLE     "Preserve color of transparent pixels?" FALSE
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-png" "<Image>/File/[Export]/Export All Images As")
 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;  TIFF  ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-tif inDir inAskAfter inKeepName inFileName inFileNumber inCompression runChoice)  ;inKeepColor inBigTiff
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (isCompression)  
;          (isKeepColor)    
;          (isBigTiff)
        )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! isCompression                    ; re-order as I did "DEFLATE" first
       (cond
        (( equal? inCompression 0 ) 3 )
        (( equal? inCompression 1 ) 1 )
        (( equal? inCompression 2 ) 2 )
        (( equal? inCompression 3 ) 4 )
        (( equal? inCompression 4 ) 5 )
        (( equal? inCompression 5 ) 6 )
        (( equal? inCompression 6 ) 0 )
       )
    )
;    (set! isKeepColor
;       (cond
;       ((equal? inKeepColor FALSE) 0 )
;       ((equal? inKeepColor TRUE) 1 )
;       )
;    )
;    (set! isBigTiff
;       (cond
;       ((equal? inBigTiff FALSE) 0 )
;       ((equal? inBigTiff TRUE) 1 )
;       )
;    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "tif" inKeepName))
     
           (file-tiff-export isInteractive image newFileName -1
                       FALSE
                       (list-ref '("adobe_deflate" "lzw" "packbits" "jpeg" "ccittfax3" "ccittfax4" "none") inCompression))

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-tif"
 "4 - As TIFF..."
 "Export all opened images at once as TIFF with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-OPTION     "Compression type" (list "DEFLATE" "LZW" "PACKBITS" "JPEG" "CCITT G3 Fax" "CCITT G4 Fax" "None...") 
; SF-TOGGLE     "Keep the color data masked by an alpha channel intact" TRUE
; SF-TOGGLE     "Export in BigTIFF variant up to 18000 PB (petabytes)" FALSE
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-tif" "<Image>/File/[Export]/Export All Images As")
 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;  BMP  ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-bmp inDir inAskAfter inKeepName inFileName inFileNumber inRLE inColorSpace inRGBformat runChoice) 
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (isRLE)  
          (isColorSpace)    
          (isRGBformat)
        )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! isRGBformat                     ; re-order as I did "32-bit RGBA 8888" first
       (cond
        (( equal? inRGBformat 0 ) 4 )
        (( equal? inRGBformat 1 ) 5 )
        (( equal? inRGBformat 2 ) 3 )
        (( equal? inRGBformat 3 ) 0 )
        (( equal? inRGBformat 4 ) 1 )
        (( equal? inRGBformat 5 ) 2 )
       )
    )
    (set! isColorSpace
       (cond
       ((equal? inColorSpace FALSE) 0 )
       ((equal? inColorSpace TRUE) 1 )
       )
    )
    (set! isRLE
       (cond
       ((equal? inRLE FALSE) 0 )
       ((equal? inRLE TRUE) 1 )
       )
    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "bmp" inKeepName))
     
           (file-bmp-export isInteractive image newFileName -1
                      isRLE isColorSpace
                      (list-ref '("rgba-8888" "rgbx-8888" "rgb-888" "rgb-565" "rgba-5551" "rgb-555") inRGBformat))

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-bmp"
 "5 - As BMP..."
 "Export all opened images at once as BMP with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-TOGGLE     "RLE Compression (Only valid for 4 & 8-bit indexed images)" FALSE
 SF-TOGGLE     "Do Not Write BITMAPV5HEADER color space data" FALSE
 SF-OPTION     "Advanced options: Export format for RGB images" (list "32-bit RGBA 8888" "32-bit RGBX 8888" "24-bit RGB 888" "16-bit RGB 565" "16-bit RGBA 5551" "16-bit RGB 555")
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-bmp" "<Image>/File/[Export]/Export All Images As")

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;  PDF  ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-pdf inDir inAskAfter inKeepName inFileName inFileNumber inVector inOmit inMask inPage inReverse runChoice) 
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)
          (isVector)  
          (isOmit)    
          (isMask)
          (isPage)
          (isReverse)
        )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )
    (set! isVector                     
       (cond
       ((equal? inVector FALSE) 0 )
       ((equal? inVector TRUE) 1 )
       )
    )
    (set! isOmit
       (cond
       ((equal? inOmit FALSE) 0 )
       ((equal? inOmit TRUE) 1 )
       )
    )
    (set! isMask
       (cond
       ((equal? inMask FALSE) 0 )
       ((equal? inMask TRUE) 1 )
       )
    )
    (set! isPage
       (cond
       ((equal? inPage FALSE) 0 )
       ((equal? inPage TRUE) 1 )
       )
    )
    (set! isReverse
       (cond
       ((equal? inReverse FALSE) 0 )
       ((equal? inReverse TRUE) 1 )
       )
    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "pdf" inKeepName))
     
           (file-pdf-export isInteractive image newFileName -1
                      isVector isOmit isMask isPage isReverse
                      TRUE FALSE TRUE)

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-pdf"
 "6 - As PDF..."
 "Export all opened images at once as PDF with your settings..."
 "PixLab"
 "GPL-v2+"
 "2023/12/12"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input a PDF base name" "PDF-"
 SF-ADJUSTMENT "Input a start number for PDF name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-TOGGLE     "Convert bitmaps to vector graphics where possible." TRUE
 SF-TOGGLE     "Omit hidden layers and layers with zero opacity." TRUE
 SF-TOGGLE     "Apply layer masks before saving." TRUE
 SF-TOGGLE     "Layers as pages (bottom layers first)" TRUE
 SF-TOGGLE     "Reverse the pages order (top layers first)" FALSE
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-pdf" "<Image>/File/[Export]/Export All Images As")
 
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;  ORA  ;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(define (script-fu-pxl-save-all-images-as-ora inDir inAskAfter inKeepName inFileName inFileNumber runChoice) 
  (let* (
          (images (car (gimp-get-images)))
          (i (vector-length images))
          (ii (vector-length images))
          (image)
          (isInteractive)         
          (newFileName "")
          (pathchar DIR-SEPARATOR)

        )
    (set! isInteractive
      (cond
        (( equal? runChoice 0 ) RUN-NONINTERACTIVE )
        (( equal? runChoice 1 ) RUN-INTERACTIVE )
        (( equal? runChoice 2 ) RUN-WITH-LAST-VALS )
      )
    )

    (while (> i 0)

      (set! image (vector-ref images (- i 1)))
      (set! newFileName (pxl-build-output-name inDir pathchar inFileName inFileNumber i ii image "ora" inKeepName))
     
           (file-openraster-export isInteractive image newFileName -1)

      (if (not (= inAskAfter TRUE)) (gimp-image-clean-all image))
      (set! i (- i 1))


 )))

(script-fu-register "script-fu-pxl-save-all-images-as-ora"
 "7 - As ORA..."
 "Export all opened images at once as ORA (OpenRaster) with your settings..."
 "PixLab"
 "GPL-v2+"
 "2024/09/25"
 "*"
 SF-DIRNAME    "Select a directory to export your images" (pxl-default-desktop-directory)
 SF-TOGGLE     "Ask me to save the XCF when closing GIMP or an image" TRUE
 SF-TOGGLE     "Keep the original name" TRUE
 SF-STRING     "Input an image base name" "IMAGE-"
 SF-ADJUSTMENT "Input a start number for image name auto-numbering" (list 1 0 999999 1 100 0 SF-SPINNER)
 SF-OPTION     "Select How to Export (Explanations in the manual)" (list "Automated: Above settings for all images" "Full control: You confirm each setting on each image" "Use settings from latest Export")
 )
 (script-fu-menu-register "script-fu-pxl-save-all-images-as-ora" "<Image>/File/[Export]/Export All Images As")
