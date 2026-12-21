<?php
/**
 * Bloki dynamiczne motywu. Renderuje je PHP, więc nie trzeba budować skryptów;
 * w edytorze pokazuje je podgląd z serwera (assets/js/bloki-edytor.js).
 *
 * mfs/naglowek          logo, menu „Menu główne”, przełącznik trybu ciemnego i przycisk menu na telefonie
 * mfs/menu              menu z wybranego miejsca (domyślnie „Stopka: Na stronie”)
 * mfs/naglowek-strony   okruszki, tytuł, zajawka i zakładki działu (strona nadrzędna i jej podstrony)
 * mfs/nawigacja-wpisow  nowszy i starszy wpis oraz link do wszystkich aktualności
 */

defined( 'ABSPATH' ) || exit;

add_action( 'init', 'mfs_zarejestruj_bloki' );
function mfs_zarejestruj_bloki() {
	wp_register_script(
		'mfs-bloki-edytor',
		get_theme_file_uri( 'assets/js/bloki-edytor.js' ),
		array( 'wp-blocks', 'wp-element', 'wp-server-side-render', 'wp-block-editor', 'wp-data' ),
		MFS_WERSJA,
		true
	);
	$wspolne = array(
		'api_version'           => 3,
		'category'              => 'theme',
		'editor_script_handles' => array( 'mfs-bloki-edytor' ),
		'supports'              => array(
			'html'     => false,
			'reusable' => false,
		),
	);
	register_block_type(
		'mfs/naglowek',
		$wspolne + array(
			'title'           => 'MFS: nagłówek z menu',
			'description'     => 'Logo, menu z miejsca „Menu główne” (Wygląd → Menu), tryb ciemny i menu na telefonie.',
			'render_callback' => 'mfs_blok_naglowek',
		)
	);
	register_block_type(
		'mfs/menu',
		$wspolne + array(
			'title'           => 'MFS: menu w stopce',
			'description'     => 'Lista linków z menu przypisanego do miejsca „Stopka: Na stronie” (Wygląd → Menu).',
			'attributes'      => array(
				'miejsce' => array(
					'type'    => 'string',
					'default' => 'stopka',
				),
				'tytul'   => array(
					'type'    => 'string',
					'default' => 'Na stronie',
				),
			),
			'render_callback' => 'mfs_blok_menu',
		)
	);
	register_block_type(
		'mfs/naglowek-strony',
		$wspolne + array(
			'title'           => 'MFS: nagłówek podstrony',
			'description'     => 'Okruszki, tytuł, zajawka i zakładki działu. Zakładki to strona nadrzędna i jej podstrony; ich nazwy można zmienić polem własnym „etykieta_zakladki”.',
			'render_callback' => 'mfs_blok_naglowek_strony',
		)
	);
	register_block_type(
		'mfs/nawigacja-wpisow',
		$wspolne + array(
			'title'           => 'MFS: nawigacja między wpisami',
			'description'     => 'Nowszy i starszy wpis oraz link do wszystkich aktualności.',
			'render_callback' => 'mfs_blok_nawigacja_wpisow',
		)
	);
}

/**
 * Pozycje pierwszego poziomu menu z danego miejsca: adres, nazwa, klasy CSS i czy to bieżąca strona lub jej dział.
 * Bez przypisanego menu: główne strony serwisu (po imporcie treści, przed konfiguracją).
 */
function mfs_pozycje_menu( $miejsce ) {
	$miejsca = get_nav_menu_locations();
	if ( empty( $miejsca[ $miejsce ] ) ) {
		return mfs_menu_zastepcze( $miejsce );
	}
	$elementy = wp_get_nav_menu_items( $miejsca[ $miejsce ], array( 'update_post_term_cache' => false ) );
	if ( ! $elementy ) {
		return array();
	}
	$pozycje = array();
	foreach ( $elementy as $element ) {
		if ( (int) $element->menu_item_parent ) {
			continue;
		}
		$strona    = 'post_type' === $element->type ? (int) $element->object_id : 0;
		$biezaca   = $strona ? mfs_biezaca_strona( $strona ) : untrailingslashit( $element->url ) === untrailingslashit( home_url( add_query_arg( array() ) ) );
		$pozycje[] = array(
			'url'     => $element->url,
			'nazwa'   => $element->title,
			'klasy'   => array_values( array_filter( (array) get_post_meta( $element->ID, '_menu_item_classes', true ) ) ),
			'biezaca' => $biezaca,
			'dzial'   => $biezaca || ( $strona && mfs_w_dziale( $strona ) ),
		);
	}
	return $pozycje;
}

/** Czy oglądana strona to ta strona (także strona z aktualnościami). */
function mfs_biezaca_strona( $strona ) {
	return ( is_page() || is_home() ) && get_queried_object_id() === $strona;
}

/** Czy oglądana strona należy do działu tej strony: jej podstrona albo wpis, gdy to strona z aktualnościami. */
function mfs_w_dziale( $strona ) {
	if ( is_page() ) {
		return in_array( $strona, get_post_ancestors( get_queried_object_id() ), true );
	}
	$aktualnosci = is_home() || is_singular( 'post' ) || is_category() || is_tag() || is_date() || is_author();
	return $aktualnosci && (int) get_option( 'page_for_posts' ) === $strona;
}

function mfs_menu_zastepcze( $miejsce ) {
	$strony = 'stopka' === $miejsce
		? array( 'aktualnosci', 'druki', 'druki/rodo', 'regulaminy', 'wyniki', 'federacja', 'kontakt', 'linki' )
		: array( 'aktualnosci', 'druki', 'regulaminy', 'wyniki', 'federacja', 'kontakt' );
	$pozycje = array();
	foreach ( $strony as $sciezka ) {
		$strona = get_page_by_path( $sciezka );
		if ( ! $strona || 'publish' !== $strona->post_status ) {
			continue;
		}
		$nazwy     = array(
			'aktualnosci' => 'Aktualności',
			'druki'       => 'Druki',
			'druki/rodo'  => 'RODO',
			'federacja'   => 'Federacja',
		);
		$pozycje[] = array(
			'url'     => get_permalink( $strona ),
			'nazwa'   => isset( $nazwy[ $sciezka ] ) ? $nazwy[ $sciezka ] : get_the_title( $strona ),
			'klasy'   => ( 'glowne' === $miejsce && 'kontakt' === $sciezka ) ? array( 'btn', 'btn--small' ) : array(),
			'biezaca' => mfs_biezaca_strona( $strona->ID ),
			'dzial'   => mfs_biezaca_strona( $strona->ID ) || mfs_w_dziale( $strona->ID ),
		);
	}
	return $pozycje;
}

function mfs_blok_naglowek( $atrybuty, $tresc, $blok ) {
	$linki = '';
	foreach ( mfs_pozycje_menu( 'glowne' ) as $pozycja ) {
		$klasy = $pozycja['klasy'];
		if ( $pozycja['dzial'] ) {
			$klasy[] = 'is-active';
		}
		$linki .= sprintf(
			"\n        <a href=\"%s\"%s%s>%s</a>",
			esc_url( $pozycja['url'] ),
			$klasy ? ' class="' . esc_attr( implode( ' ', $klasy ) ) . '"' : '',
			$pozycja['biezaca'] ? ' aria-current="page"' : '',
			esc_html( $pozycja['nazwa'] )
		);
	}
	$nazwa = 'Małopolska Federacja Sportu';
	ob_start();
	?>
<div <?php echo get_block_wrapper_attributes( array( 'class' => 'wrap header-inner' ) ); ?>>
      <a class="brand" href="<?php echo esc_url( home_url( '/' ) ); ?>"<?php echo is_front_page() ? ' aria-current="page"' : ''; ?> aria-label="<?php echo esc_attr( $nazwa ); ?> – strona główna">
        <svg class="brand-mark" viewBox="0 0 46 40" width="46" height="40" aria-hidden="true">
          <path d="M4 34 12 6h5L9 34z" fill="#8ac02a"/>
          <path d="M13 34 21 6h5l-8 28z" fill="#ffc700"/>
          <path d="M22 34 30 6h5l-8 28z" fill="#2ec0f0"/>
          <path d="M31 34 39 6h5l-8 28z" fill="#e6007e"/>
        </svg>
        <span class="brand-name"><span>Małopolska</span> <span>Federacja Sportu</span></span>
      </a>
      <nav id="site-nav" aria-label="Główna"><?php echo $linki; // Zbudowane wyżej z escapowanych części. ?>

      </nav>
      <div class="header-actions">
        <button type="button" class="icon-btn theme-toggle" aria-label="Tryb ciemny" aria-pressed="false">
          <svg class="icon-moon" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>
          <svg class="icon-sun" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></g></svg>
        </button>
        <button type="button" class="icon-btn menu-toggle" aria-label="Menu" aria-expanded="false" aria-controls="site-nav">
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        </button>
      </div>
    </div>
	<?php
	return ob_get_clean();
}

function mfs_blok_menu( $atrybuty ) {
	$miejsce = isset( $atrybuty['miejsce'] ) ? $atrybuty['miejsce'] : 'stopka';
	$tytul   = isset( $atrybuty['tytul'] ) ? $atrybuty['tytul'] : '';
	$linki   = '';
	foreach ( mfs_pozycje_menu( $miejsce ) as $pozycja ) {
		$linki .= sprintf(
			"\n    <li><a href=\"%s\"%s>%s</a></li>",
			esc_url( $pozycja['url'] ),
			$pozycja['biezaca'] ? ' aria-current="page"' : '',
			esc_html( $pozycja['nazwa'] )
		);
	}
	return sprintf(
		'<nav %s>%s<ul class="footer-cols">%s</ul></nav>',
		get_block_wrapper_attributes( array( 'aria-label' => $tytul ? $tytul : 'Strona' ) ),
		$tytul ? '<h2 class="footer-title">' . esc_html( $tytul ) . '</h2>' : '',
		$linki
	);
}

/**
 * Nagłówek podstrony, wpisu, listy wpisów, archiwum, wyszukiwania i strony 404.
 * W edytorze (podgląd z serwera) używa edytowanej strony, a w edytorze szablonów pokazuje przykład.
 */
function mfs_blok_naglowek_strony( $atrybuty, $tresc, $blok ) {
	$strona_glowna = '<li><a href="' . esc_url( home_url( '/' ) ) . '">Strona główna</a></li>';
	$okruszki      = array( $strona_glowna );
	$tytul         = '';
	$zajawka       = '';
	$meta          = '';
	$zakladki      = '';
	$wpisy         = (int) get_option( 'page_for_posts' );

	$post = null;
	if ( is_singular() ) {
		$post = get_queried_object();
	} elseif ( is_home() && $wpisy ) {
		$post = get_post( $wpisy );
	} elseif ( defined( 'REST_REQUEST' ) && REST_REQUEST ) {
		$post = get_post();
	}

	if ( $post instanceof WP_Post && 'post' === $post->post_type ) {
		if ( $wpisy ) {
			$okruszki[] = '<li><a href="' . esc_url( get_permalink( $wpisy ) ) . '">' . esc_html( get_the_title( $wpisy ) ) . '</a></li>';
		}
		$tytul = get_the_title( $post );
		$meta  = sprintf(
			'<p class="page-meta"><time datetime="%s">%s</time></p>',
			esc_attr( get_the_date( 'Y-m-d', $post ) ),
			esc_html( get_the_date( 'j F Y', $post ) )
		);
	} elseif ( $post instanceof WP_Post ) {
		$przodkowie = array_reverse( get_post_ancestors( $post ) );
		foreach ( $przodkowie as $przodek ) {
			$nazwa      = get_post_meta( $przodek, 'etykieta_dzialu', true );
			$okruszki[] = '<li><a href="' . esc_url( get_permalink( $przodek ) ) . '">' . esc_html( $nazwa ? $nazwa : get_the_title( $przodek ) ) . '</a></li>';
		}
		$tytul    = get_the_title( $post );
		$zajawka  = $post->post_excerpt;
		$zakladki = mfs_zakladki( $post, $przodkowie ? $przodkowie[0] : $post->ID );
	} elseif ( is_search() ) {
		$tytul = 'Wyniki wyszukiwania: „' . esc_html( get_search_query() ) . '”';
	} elseif ( is_archive() ) {
		$tytul   = get_the_archive_title();
		$zajawka = wp_strip_all_tags( get_the_archive_description() );
	} elseif ( is_404() ) {
		$tytul   = 'Nie ma takiej strony';
		$zajawka = 'Adres mógł się zmienić po przeniesieniu strony. Zacznij od menu powyżej albo od strony głównej.';
	} else {
		$tytul   = 'Tytuł strony';
		$zajawka = 'Zajawka strony (pole „Zajawka” w ustawieniach strony).';
	}

	ob_start();
	?>
<header <?php echo get_block_wrapper_attributes( array( 'class' => 'page-head' ) ); ?>>
      <div class="wrap">
        <nav class="crumbs" aria-label="Jesteś tutaj"><ol><?php echo implode( '', $okruszki ); // Escapowane wyżej. ?></ol></nav>
        <h1><?php echo wp_kses_post( $tytul ); ?></h1>
		<?php if ( $zajawka ) : ?>
        <p class="lead"><?php echo wp_kses_post( wptexturize( $zajawka ) ); ?></p>
		<?php endif; ?>
		<?php echo $meta; // Escapowane wyżej. ?>
      </div>
      <div class="page-stripe" aria-hidden="true"></div><?php echo $zakladki; // Escapowane w mfs_zakladki(). ?>

    </header>
	<?php
	return ob_get_clean();
}

/**
 * Zakładki działu: strona nadrzędna i jej opublikowane podstrony (kolejność: atrybut „Kolejność”).
 * Nazwa zakładki to pole własne „etykieta_zakladki” albo tytuł strony.
 */
function mfs_zakladki( $post, $dzial_id ) {
	$podstrony = get_pages(
		array(
			'parent'      => $dzial_id,
			'sort_column' => 'menu_order,post_title',
		)
	);
	if ( ! $podstrony ) {
		return '';
	}
	$linki = '';
	foreach ( array_merge( array( get_post( $dzial_id ) ), $podstrony ) as $strona ) {
		$etykieta = get_post_meta( $strona->ID, 'etykieta_zakladki', true );
		$linki   .= sprintf(
			"\n          <li><a href=\"%s\"%s>%s</a></li>",
			esc_url( get_permalink( $strona ) ),
			$strona->ID === $post->ID ? ' aria-current="page"' : '',
			esc_html( $etykieta ? $etykieta : get_the_title( $strona ) )
		);
	}
	$dzial = get_post_meta( $dzial_id, 'etykieta_dzialu', true );
	return sprintf(
		"\n      <nav class=\"tabs\" aria-label=\"%s: zakładki\">\n        <ul class=\"wrap\">%s\n        </ul>\n      </nav>",
		esc_attr( $dzial ? $dzial : get_the_title( $dzial_id ) ),
		$linki
	);
}

function mfs_blok_nawigacja_wpisow() {
	if ( ! is_singular( 'post' ) ) {
		return '';
	}
	$linki = '';
	$nowszy = get_next_post();
	$starszy = get_previous_post();
	if ( $nowszy ) {
		$linki .= sprintf( '<a class="post-nav-newer" href="%s"><span>Nowszy wpis</span>%s</a>', esc_url( get_permalink( $nowszy ) ), esc_html( get_the_title( $nowszy ) ) );
	}
	if ( $starszy ) {
		$linki .= sprintf( '<a class="post-nav-older" href="%s"><span>Starszy wpis</span>%s</a>', esc_url( get_permalink( $starszy ) ), esc_html( get_the_title( $starszy ) ) );
	}
	$wpisy     = (int) get_option( 'page_for_posts' );
	$wszystkie = $wpisy ? get_permalink( $wpisy ) : home_url( '/' );
	return sprintf(
		'<nav %s aria-label="Inne wpisy"><div class="wrap post-nav-inner">%s<a class="post-nav-all" href="%s">Wszystkie aktualności</a></div></nav>',
		get_block_wrapper_attributes( array( 'class' => 'post-nav' ) ),
		$linki,
		esc_url( $wszystkie )
	);
}

// Data wpisu na listach aktualności: duży dzień i mniejszy miesiąc z rokiem (blok Data wpisu z klasą news-date).
add_filter( 'render_block_core/post-date', 'mfs_data_wpisu', 10, 2 );
function mfs_data_wpisu( $html, $blok ) {
	if ( empty( $blok['attrs']['className'] ) || false === strpos( $blok['attrs']['className'], 'news-date' ) ) {
		return $html;
	}
	return preg_replace( '#(<time[^>]*>)\s*(\d{1,2})\.?\s+(.+?)\s*</time>#u', '$1<span class="day">$2</span> <span class="month">$3</span></time>', $html );
}

// Bez przedrostka „Kategoria:” w tytule archiwum.
add_filter( 'get_the_archive_title_prefix', '__return_empty_string' );
