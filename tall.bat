[33mcommit c3602657b9dec99dbbe766f83610c22014686d5d[m[33m ([m[1;36mHEAD[m[33m -> [m[1;32mmaster[m[33m, [m[1;33mtag: [m[1;33mSNAPSHOT_2025_12_23[m[33m)[m
Author: Kevin19830717 <tk_19830717@qq.com>
Date:   Tue Dec 23 12:49:39 2025 +0800

    snapshot 2025-12-23 current state

 .../index/audio_decoder_reg.c.6FFA78F394442081.idx |    Bin [31m0[m -> [32m7686[m bytes
 .../index/audio_device.c.86967232BDD6FC34.idx      |    Bin [31m0[m -> [32m5404[m bytes
 .../index/audio_encoder_reg.c.93BA2738B68E2A53.idx |    Bin [31m0[m -> [32m7558[m bytes
 .../clangd/index/bth_device.c.306795E51C20C2D2.idx |    Bin [31m0[m -> [32m5392[m bytes
 .cache/clangd/index/cdc.h.8A2891D23B1CBBFD.idx     |    Bin [31m0[m -> [32m28076[m bytes
 .../clangd/index/cdc_device.c.EF3CD3481391C49A.idx |    Bin [31m0[m -> [32m5392[m bytes
 .cache/clangd/index/dcd.h.1067BBA8C346916F.idx     |    Bin [31m0[m -> [32m9464[m bytes
 .../clangd/index/dcd_dwc2.c.58E97EC0AE800FE9.idx   |    Bin [31m0[m -> [32m28834[m bytes
 .../descriptors_control.c.8823CB52A53D502B.idx     |    Bin [31m0[m -> [32m13376[m bytes
 .../descriptors_control.h.B6DC0BCB5ABEF6F9.idx     |    Bin [31m0[m -> [32m1814[m bytes
 .../clangd/index/dfu_device.c.D60C4BF19451AD2A.idx |    Bin [31m0[m -> [32m5392[m bytes
 .../index/dfu_rt_device.c.0497F72E267D959E.idx     |    Bin [31m0[m -> [32m5400[m bytes
 .../index/dwc2_common.c.F76AFEFF4CA05519.idx       |    Bin [31m0[m -> [32m10124[m bytes
 .../index/dwc2_common.h.90A8F7F5E43697F8.idx       |    Bin [31m0[m -> [32m3808[m bytes
 .../clangd/index/dwc2_esp32.h.A94CF10251241EF3.idx |    Bin [31m0[m -> [32m2980[m bytes
 .../clangd/index/dwc2_type.h.090DD22C76E5D8F8.idx  |    Bin [31m0[m -> [32m78730[m bytes
 .../index/ecm_rndis_device.c.69DDE1DB47291A10.idx  |    Bin [31m0[m -> [32m5410[m bytes
 .cache/clangd/index/es8388.c.3DD7C38AC684CB91.idx  |    Bin [31m0[m -> [32m13546[m bytes
 .cache/clangd/index/es8388.h.F9FE738051528444.idx  |    Bin [31m0[m -> [32m3252[m bytes
 .../index/esp_aac_dec.h.289C2D9B7CF9E895.idx       |    Bin [31m0[m -> [32m4798[m bytes
 .../index/esp_aac_enc.h.55FEF1BD423C06E0.idx       |    Bin [31m0[m -> [32m6974[m bytes
 .../index/esp_adpcm_dec.h.8118E305F14C93F3.idx     |    Bin [31m0[m -> [32m4334[m bytes
 .../index/esp_adpcm_enc.h.2673A2FD1B3B2319.idx     |    Bin [31m0[m -> [32m5826[m bytes
 .../index/esp_alac_dec.h.140F0B8C144B6D04.idx      |    Bin [31m0[m -> [32m4182[m bytes
 .../index/esp_alac_enc.h.D1D60423FF4E2E43.idx      |    Bin [31m0[m -> [32m5962[m bytes
 .../index/esp_amrnb_dec.h.8AA3AC9E3D9E41E1.idx     |    Bin [31m0[m -> [32m3946[m bytes
 .../index/esp_amrnb_enc.h.75A6C0D3FDDDCE4C.idx     |    Bin [31m0[m -> [32m8134[m bytes
 .../index/esp_amrwb_dec.h.D96483CE7F9306DE.idx     |    Bin [31m0[m -> [32m3894[m bytes
 .../index/esp_amrwb_enc.h.E3E7C42BD92A1080.idx     |    Bin [31m0[m -> [32m8186[m bytes
 .../index/esp_audio_dec.h.388ADFE446CBBD79.idx     |    Bin [31m0[m -> [32m9028[m bytes
 .../esp_audio_dec_default.h.DB35644022D21F74.idx   |    Bin [31m0[m -> [32m3228[m bytes
 .../index/esp_audio_dec_reg.h.9835FD97E0E60900.idx |    Bin [31m0[m -> [32m3020[m bytes
 .../index/esp_audio_enc.h.6BF8A4C2862C3611.idx     |    Bin [31m0[m -> [32m8982[m bytes
 .../esp_audio_enc_default.h.1337C2DCB31A1E9C.idx   |    Bin [31m0[m -> [32m2848[m bytes
 .../index/esp_audio_enc_reg.h.17CD2D5AE797E898.idx |    Bin [31m0[m -> [32m3400[m bytes
 .../esp_audio_simple_dec.h.73B7A86E8F429C70.idx    |    Bin [31m0[m -> [32m12328[m bytes
 ...audio_simple_dec_default.h.A3AA248118AB12B5.idx |    Bin [31m0[m -> [32m2592[m bytes
 ...esp_audio_simple_dec_reg.h.21FD3C2279646DCB.idx |    Bin [31m0[m -> [32m2708[m bytes
 .../index/esp_audio_types.h.546492E6A41C0B66.idx   |    Bin [31m0[m -> [32m4240[m bytes
 .../esp_es_parse_types.h.13B5F1314681C104.idx      |    Bin [31m0[m -> [32m8120[m bytes
 .../index/esp_flac_dec.h.704B3455544E191E.idx      |    Bin [31m0[m -> [